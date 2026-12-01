# endcord - Copyright (C) 2025-2026 SparkLost. All Rights Reserved.
# Source-available under the Endcord License. See LICENSE for terms.
# Redistribution of modified versions is not permitted.

import argparse
import importlib.metadata
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from datetime import datetime

from tools import uvcompat

CUSTOM_CFLAGS = [
    "-DNDEBUG",
    "-g0",
    "-O2",
    "-mtune=generic",
    "-fno-semantic-interposition",
    "-fno-strict-overflow",
    "-fvisibility=hidden",
    # "-flto=thin",
]
CUSTOM_CXXFLAGS = CUSTOM_CFLAGS
CUSTOM_LDFLAGS = [
    "-Wl,-s",
    "-Wl,-O1",
    "-Wl,--sort-common",
    "-Wl,--as-needed",
    "-Wl,-z,pack-relative-relocs",
    "-Wl,--exclude-libs,ALL",
    # "-flto=thin",
]
UNSAFE_FLAGS = [   # unsafe to use when building some libraries
    "-fvisibility=hidden",
]
CFLAGS_OLD = os.environ.get("CFLAGS", "")
CXXFLAGS_OLD = os.environ.get("CFLAGS", "")
LDFLAGS_OLD = os.environ.get("CFLAGS", "")

RED = "\033[1;31m"
PURPLE = "\033[1;35m"

if sys.platform.startswith("android"):
    sys.platform = "linux"
if "bsd" in sys.platform:
    sys.platform = "linux"


class Tee:
    """Class that splits stdout and stderr to terminal stdout and log file"""
    ANSI_ESCAPE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")

    def __init__(self, filename):
        self.terminal = sys.stdout
        self.file = open(filename, "w", encoding="utf-8")

    def write(self, message):   # noqa
        self.terminal.write(message)
        clean_message = self.ANSI_ESCAPE.sub("", message)
        self.file.write(clean_message)
        self.flush()

    def flush(self):   # noqa
        self.terminal.flush()
        self.file.flush()

    def isatty(self):   # noqa
        return self.terminal.isatty()

    def __getattr__(self, name):   # noqa
        return getattr(self.terminal, name)


sys.stdout = Tee("build.log")
sys.stderr = sys.stdout


def load_build_config():
    """Load build config from pyproject.toml"""
    if os.path.exists("pyproject.toml"):
        with open("pyproject.toml", "rb") as f:
            data = tomllib.load(f)
        return data.get("build", {})
    print("pyproject.toml file not found", file=sys.stderr)
    sys.exit(1)


def get_app_name():
    """Get app name from pyproject.toml"""
    if os.path.exists("pyproject.toml"):
        with open("pyproject.toml", "rb") as f:
            data = tomllib.load(f)
        if "project" in data and "version" in data["project"]:
            return str(data["project"]["name"])
        print("App name not specified in pyproject.toml", file=sys.stderr)
        sys.exit(1)
    print("pyproject.toml file not found", file=sys.stderr)
    sys.exit(1)


def get_media_packages():
    """Get media packages from pyproject.toml"""
    if os.path.exists("pyproject.toml"):
        with open("pyproject.toml", "rb") as f:
            data = tomllib.load(f)
        dependencies = data["dependency-groups"]["media"]
        names = []
        for dependency in dependencies:
            names.append(re.split(r"[<>=!~]", dependency)[0].strip())
        return names
    print("pyproject.toml file not found", file=sys.stderr)
    sys.exit(1)


def get_version_number():
    """Get version number from pyproject.toml"""
    if os.path.exists("pyproject.toml"):
        with open("pyproject.toml", "rb") as f:
            data = tomllib.load(f)
        if "project" in data and "version" in data["project"]:
            return str(data["project"]["version"])
        print("Version not specified in pyproject.toml", file=sys.stderr)
        sys.exit(1)
    print("pyproject.toml file not found", file=sys.stderr)
    sys.exit(1)


def supports_color():
    """Return True if the running terminal supports ANSI colors"""
    if sys.platform == "win32":
        return (os.getenv("ANSICON") is not None or
            os.getenv("WT_SESSION") is not None or
            os.getenv("TERM_PROGRAM") == "vscode" or
            os.getenv("TERM") in ("xterm", "xterm-color", "xterm-256color")
        )
    if not sys.stdout.isatty():
        return False
    return os.getenv("TERM", "") != "dumb"


build_config = load_build_config()

PYTHON_MAJOR = int(build_config.get("python_max", "3.15.2").split(".")[0])
PYTHON_MAX_MINOR = int(build_config.get("python_max", "3.15.2").split(".")[1])
PYTHON_PATCH = int(build_config.get("python_max", "3.15.2").split(".")[2])
PYTHON_FREETHREADED = int(build_config.get("python_freethreaded", "3.14.10").split(".")[1])
PYTHON_LAST_SAFE = int(build_config.get("python_last_safe", "3.14.10").split(".")[1])
CURSES_TAG = build_config.get("curses_tag", "v6_6_20261114")
WINDOWED_DEPS = load_build_config().get("windowed_deps", [])
GVSBUILD_RELEASE = load_build_config().get("gvsbuild_release", "2026.10.0")
GVSBUILD_RELEASE_OLD = load_build_config().get("gvsbuild_release_old", "2026.8.0")
APP_NAME = get_app_name()
APP_VERSION = get_version_number()
USE_COLOR = supports_color()
if sys.platform == "win32":
    WINDOWED_DEPS = [x for x in WINDOWED_DEPS if ("pygobject" not in x.lower() and "pycairo" not in x.lower())]


def fprint(text, color=PURPLE, prefix=f"[{APP_NAME.capitalize()} Build Script]: ", file=sys.stdout):
    """Print colored text prefixed with text, default is light purple"""
    if USE_COLOR and color:
        print(f"{color}{prefix}{text}\033[0m", file=file, flush=True)
    else:
        print(f"{prefix}{text}", file=file, flush=True)


def iprint(text, indent=2, color=None):
    """Print inented low importance text belonging to build step"""
    if color:
        fprint(text, prefix=(indent * " "), color=color)
    else:
        print(f"{indent * " "}{text}", flush=True)


def backup_file(file_path, backup_path, overwrite=False):
    """Backup file by creating backup_path version of it"""
    if os.path.exists(backup_path):
        if overwrite:
            os.remove(backup_path)
        else:
            return
    shutil.copy2(file_path, backup_path)


def restore_file(file_path, backup_path):
    """Restore file from backup_path if its found"""
    if not os.path.exists(backup_path):
        return
    os.replace(backup_path, file_path)


def check_avx2():
    """Check if AVX2 is supported, can only check on linux"""
    if sys.platform == "linux":
        try:
            with open("/proc/cpuinfo", "r", encoding="utf-8") as f:
                return "avx2" in f.read().lower()
        except FileNotFoundError:
            return False
    return False


def is_gil_enabled():
    """Safely check if GIL is enabled"""
    try:
        return sys._is_gil_enabled()
    except AttributeError:
        return True


def get_python_version():
    """Get python major and minor versions"""
    if shutil.which("uv"):
        try:
            version_result = uvcompat.run(["uv", "run", "--no-sync", "python", "-VV"], capture_output=True, text=True, check=True)
        except subprocess.CalledProcessError as e:
            fprint(f"uv error: {e}", color=RED, prefix="", file=sys.stderr)
            return sys.version_info.major, sys.version_info.minor, not is_gil_enabled()
        all_parts = version_result.stdout.strip().split(" ")
        version_parts = all_parts[1].split(".")
        if len(version_parts) < 2:
            return sys.version_info.major, sys.version_info.minor, not is_gil_enabled()
        return int(version_parts[0]), int(version_parts[1]), "free-threading" in all_parts[2]
    return sys.version_info.major, sys.version_info.minor, not is_gil_enabled()


def get_nice_python_version():
    """Get clean python version"""
    version = sys.version
    start = version.find("(++")
    if start < 0:
        return version
    return version[:start] + version[version.find(")", start):]


def check_python():
    """Check python version and print warning, and return True if running inside pure python (no uv)"""
    if sys.version_info.major != 3:
        fprint(f"Python {sys.version_info.major} is not supported. Only Python 3 is supported.", color=RED, prefix="", file=sys.stderr)
        sys.exit(1)

    if uvcompat.in_env():
        if sys.version_info.minor < 12 or sys.version_info.minor > PYTHON_MAX_MINOR:
            fprint(f'WARNING: Python {sys.version_info.major}.{sys.version_info.minor} is not supported but build may succeed. Run "python build.py" to let uv download and setup recommended temporary python interpreter.', color=RED)
        if not is_gil_enabled():
            if sys.version_info.minor == PYTHON_FREETHREADED:
                fprint("WARNING: While endcord works with freethreaded python, final binary is much larger. Nuitka doesnt yet support freethreaded python, so build is likely to fail.", color=RED)
            else:
                fprint(f'WARNING: Endcord is known to only build with freethreaded python version 3.{PYTHON_FREETHREADED}. Build is likely to fail on other versions. Run "python build.py" to let uv download and setup recommended temporary python interpreter, optionally with flag "--freethreaded".', color=RED)
        return False

    if not uvcompat.HAS_UV:
        return True

    try:
        uvcompat.run(["uv", "--version"], capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as e:
        fprint(f"uv error: {e}", color=RED, prefix="", file=sys.stderr)
        sys.exit(1)
    except FileNotFoundError:
        fprint("uv command not found, please ensure uv is installed and in PATH", color=RED, prefix="", file=sys.stderr)
        sys.exit(1)
    return True


def ensure_python(freethreaded, safe=False):
    """Check current python and download correct python if needed"""
    if safe:
        selected_version = PYTHON_LAST_SAFE
    else:
        selected_version = PYTHON_MAX_MINOR

    _, minor, have_freethreaded = get_python_version()
    if not uvcompat.HAS_UV:   # cant download python without uv
        if minor != selected_version or freethreaded != have_freethreaded:
            fprint("WARNING: uv not found, cant set up requested python, using current one", color=RED)
        return None, have_freethreaded
    if minor == selected_version and freethreaded == have_freethreaded:
        return None, have_freethreaded

    if freethreaded:
        version = f"{PYTHON_MAJOR}.{PYTHON_FREETHREADED}+freethreaded"
    else:
        version = f"{PYTHON_MAJOR}.{selected_version}"
        # ensure there is no same-name freethreaded python
        uvcompat.run(["uv", "python", "uninstall", f"{PYTHON_MAJOR}.{minor}+freethreaded"], check=False)

    freethreaded_string = "freethreaded " if freethreaded else ""
    fprint(f"Setting up {freethreaded_string}python {version} for this project")
    uvcompat.run(["uv", "python", "install", version], check=True)

    return version, have_freethreaded or freethreaded


def ensure_gtk():
    """Check if gtk is installed and properly configured on this system (linux/windows), on windows setup gvsbuild"""
    if os.environ.get("SKIP_GTK"):
        # SKIP_GTK comes from gh workflow that has gi instaalled but not gtk (since gtk is not needed to build)
        return True

    if sys.platform == "win32":
        gtk_path = f"{os.path.dirname(os.path.abspath(__file__))}\\.gtk"
        if not os.path.exists(gtk_path):
            if sys.version_info.minor <= 14:
                setup_gvsbuild(GVSBUILD_RELEASE_OLD)
            else:
                setup_gvsbuild(GVSBUILD_RELEASE)
        if not os.path.exists(gtk_path):
            return False
        os.add_dll_directory(gtk_path)
        if "gtk\\bin" not in os.environ.get("PATH", ""):
            os.environ["Path"] = f"{gtk_path}\\bin;" + os.environ.get("Path", "")
            os.environ["LIB"] = f"{gtk_path}\\lib;" + os.environ.get("LIB", "")
        wheels_path = os.path.join(gtk_path, "wheels")
        if os.path.exists(wheels_path):
            return wheels_path
        return False

    if sys.platform == "linux":
        def not_installed(dependency):
            fprint(f"{dependency} could not be found on system", color=RED)
            iprint(f"Install {dependency} with your package manager", color=RED)
        try:
            result = subprocess.run(["pkg-config", "--exists", "gtk+-3.0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            if result.returncode != 0:
                not_installed("GTK3")
            result = subprocess.run(["pkg-config", "--exists", "girepository-2.0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            if result.returncode != 0:
                not_installed("libgirepository")
            return result.returncode == 0
        except FileNotFoundError:
            try:
                output = subprocess.check_output(["ldconfig", "-p"], text=True, stderr=subprocess.DEVNULL)
                if "libgtk-3.so" not in output:
                    not_installed()
                return "libgtk-3.so" in output
            except (subprocess.SubprocessError, FileNotFoundError):
                not_installed()
                return False
    return True


def generate_ico(source_img):
    """Generate icon file from png"""
    if not shutil.which("magick"):
        return
    subprocess.run([
        "magick",
        source_img,
        "-define", "icon:auto-resize=256,128,64,48,32,16",
        os.path.splitext(source_img)[0] + ".ico",
    ], capture_output=True, text=True, check=True)


def check_patchelf():
    """Patchelf is required for nuitka, so check early if its installed"""
    if sys.platform != "linux":
        return

    patchelf_path = shutil.which("patchelf")
    if not patchelf_path:
        fprint("Patchelf is required for building with nuitka. Please install it first.", color=RED)
        sys.exit(1)
    try:
        result = subprocess.run([patchelf_path, "--version"], capture_output=True, text=True, check=True)
        output = result.stdout.strip().lower()
        if not output.startswith("patchelf "):
            return
        if output.split(" ")[1].startswith("0.18."):
            fprint("Patchelf version 0.18.0 is a known buggy release, nuitka will likely refuse to use it! Please upgrade or downgrade it.", color=RED)
    except Exception:
        pass


def get_bin_version(binary):
    """Try to get version of given binary executable"""
    executable_path = shutil.which(binary)
    if not executable_path:
        return "Not installed"
    try:
        result = subprocess.run([executable_path, "--version"], capture_output=True, text=True, check=True)
        return f"{result.stdout.splitlines()[0].strip()} [{executable_path}]"
    except Exception:
        return "Failed to query version"


def print_env_info():
    """Print relevant environment information to build process"""
    import platform
    fprint("Environment information")
    iprint(f"OS/Platform  : {platform.system()} {platform.release()}")
    iprint(f"Architecture : {platform.machine()}")
    iprint(f"CPU Cores    : {os.cpu_count()}")
    try:
        version = uvcompat.run(["uv", "--version"], capture_output=True, text=True, check=True)
        iprint(f"uv           : {version.stdout.strip().removeprefix("uv ")}")
    except Exception:
        iprint("uv           : Not installed")
    iprint(f"Python       : {get_nice_python_version()}")
    iprint(f"GCC          : {get_bin_version("gcc")}")
    iprint(f"Clang        : {get_bin_version("clang")}")
    if platform.system() == "Windows":
        cl_path = shutil.which("cl")
        iprint(f"MSVC         : {cl_path if cl_path else "Not in PATH"}")
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        branch = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], text=True).strip()
        status = subprocess.check_output(["git", "status", "--porcelain"], text=True).strip()
        iprint(f"Git Commit   : {commit}")
        iprint(f"Git Branch   : {branch}")
        iprint(f"Modified     : {"Yes" if status else "No"}")
    except Exception:
        iprint("Git Info     : Not a git repository or git not installed")


def check_deps(*deps):
    """Check if specified dependencies are installed"""
    for dep in deps:
        if importlib.util.find_spec(dep) is None:
            return False
    return True


def setup_dependencies(level, set_dev, silent=False):
    """Setup first stage of dependencies based on provided level"""
    restore_file("pyproject.toml", ".pyproject.toml.bak")

    if level == "FULL" and (not check_deps("av", "dave", "PIL", "nacl") or (set_dev and not check_deps("nuitka"))):
        uvcompat.run(["uv", "sync", "--group=media"] + (["--group=build"] if set_dev else []), check=True)

    elif level == "MEDIUM" and (not check_deps("PIL") or check_deps("av") or (set_dev and not check_deps("nuitka"))):
        uvcompat.run(["uv", "sync"] + (["--group=build"] if set_dev else []), check=True)
        with open("pyproject.toml", "rb") as f:
            media_deps = tomllib.load(f).get("dependency-groups", {}).get("media", {})
        medium_deps = load_build_config().get("medium_deps", [])
        for media_dep in media_deps:
            if any(x in media_dep for x in medium_deps):
                uvcompat.run(["uv", "pip", "install", media_dep], check=True)

    elif level == "LITE" and (check_deps("PIL") or not check_deps("numpy") or (set_dev and not check_deps("nuitka"))):
        uvcompat.run(["uv", "sync"] + (["--group=build"] if set_dev else []), check=True)

    elif level == "MINI":
        backup_file("pyproject.toml", ".pyproject.toml.bak")
        uvcompat.run(["uv", "remove", *build_config.get("mini_exclude_deps")], check=True)
        if set_dev:
            uvcompat.run(["uv", "sync", "--group=build"], check=True)
        fprint("WARNING: pyproject.toml is modified! Backup is '.pyproject.toml.bak'", color=RED)

    elif level == "MICRO":
        backup_file("pyproject.toml", ".pyproject.toml.bak")
        uvcompat.run(["uv", "remove", *build_config.get("micro_exclude_deps")], check=True)
        if set_dev:
            uvcompat.run(["uv", "sync", "--group=build"], check=True)
        fprint("WARNING: pyproject.toml is modified! Backup is '.pyproject.toml.bak'", color=RED)

    if not silent:
        fprint(f"Environment configured to endcord-{level} with{"" if set_dev else "out"} build dependencies")


def force_ujson():
    """Remove orjson and install ujson instead"""
    uvcompat.run(["uv", "-q", "pip", "uninstall", "orjson"], check=False, capture_output=True)
    uvcompat.run(["uv", "-q", "pip", "install", "ujson"], check=True)
    fprint("Switched orjson -> ujson")


def setup_gvsbuild(gvsbuild_release):
    """Download gvsbuild and set it up in ./.gtk dir"""
    import urllib.request
    import zipfile
    fprint("Setting up GTK3")
    url = f"https://github.com/wingtk/gvsbuild/releases/download/{gvsbuild_release}/GTK3_Gvsbuild_{gvsbuild_release}_x64.zip"
    project_dir = os.getcwd()
    target_dir = os.path.join(project_dir, ".gtk")
    zip_path = os.path.join(project_dir, "gtk_temp.zip")
    try:
        os.makedirs(target_dir, exist_ok=True)
        iprint(f"Downloading gvsbuild GTK3 release {gvsbuild_release}...")
        urllib.request.urlretrieve(url, zip_path)
        iprint(f"Extracting to {target_dir}...")
        with zipfile.ZipFile(zip_path, "r") as zip_ref:
            for file_info in zip_ref.infolist():
                if file_info.is_dir():
                    continue
                _, ext = os.path.splitext(file_info.filename)
                if ext.lower() in (".dll", ".whl", ".typelib") and "python" not in file_info.filename.split("/"):
                    zip_ref.extract(file_info, path=target_dir)
        os.remove(zip_path)
        # remove unused dlls
        for item in os.listdir(os.path.join(target_dir, "lib")):
            item_path = os.path.join(os.path.join(target_dir, "lib"), item)
            if os.path.isdir(item_path) and "girepository" not in item:
                shutil.rmtree(item_path)
        to_delete = (
            "rsvg", "libcrypto", "gtk-4", "gtkmm", "giomm", "gettext", "xml2", "libssl", "sigc",
            "cairo-script", "glibmm", "gtksourceview", "gdkmm", "pcre2-16", "pcre2-32", "turbojpeg",
            "atkmm", "pangomm", "cairomm", "girepository-1", "graphene", "pkgconf", "pcre2-posix",
            "gailutil", "asprintf", "gthread", "teextstyle", "harfbuzz-cairo", "harfbuzz-gpu"
            "harfbuzz-subset", "harfbuzz-gobject", "harfbuzz-vector", "harfbuzz-raster",

        )
        for filename in os.listdir(os.path.join(target_dir, "bin")):
            if filename.startswith(to_delete):
                os.remove(os.path.join(os.path.join(target_dir, "bin"), filename))
    except Exception as e:
        iprint(f"Error setting up gvsbuild: {e}", color=RED)
        return False
    return True


def build_third_party_licenses(exclude=[]):
    """Collect and build all licenses found in venv into THIRD_PARTY_LICENSES.txt file"""
    fprint("Building list of third party licenses")
    uvcompat.run(["uv", "pip", "install", "pip-licenses"], check=True)
    command = [
        "uv", "run", "pip-licenses",
        "--ignore-packages", *exclude,
        "--format=plain-vertical",
        "--no-license-path",
        "--with-license-file",
        "--output-file=THIRD_PARTY_LICENSES.txt",
    ]
    uvcompat.run(command, check=True)
    uvcompat.run(["uv", "pip", "uninstall", "pip-licenses", "prettytable", "wcwidth"], check=True)
    shutil.rmtree("build")
    sys.exit(0)


def get_cython_bins(directory="endcord_cython", startswith=None):
    """Get list of all cython built binaries"""
    files = os.listdir(directory)
    bins = []
    for file in files:
        if (not startswith or file.startswith(startswith)) and (file.endswith(".pyd") or file.endswith(".so")):
            bins.append(file)
    return bins


def get_rplative_lib(name, directory="endcord"):
    """Get relative path of rnnoise library in given directory"""
    for filename in (f"{name}.so", f"{name}.dll", f"{name}librnnoise.dylib"):
        path = os.path.join(directory, filename)
        if os.path.exists(path):
            return path


def find_file_in_venv(lib_name, file_name, silent=False, recurse=False, startswith=False):
    """Search for file in specified library in current venv"""
    if isinstance(file_name, list):
        file_name = os.path.join(*file_name)
    for root, dirs, files in os.walk(".venv"):
        path_parts = root.split(os.sep)
        if lib_name in path_parts:
            if not recurse and path_parts[-1] != lib_name:
                continue
            for f in files:
                if (startswith and f.startswith(file_name)) or f == file_name:
                    return os.path.join(root, f)
    if not silent:
        iprint(f"{lib_name}/{file_name} not found")
    return None


def check_venv_file_size(lib_name, file_name, min_file_size):
    """Crude way to check if this is already custom compiled library or downloaded binary; return True if it should be built"""
    path = find_file_in_venv(lib_name, file_name, silent=True, recurse=True, startswith=True)
    if not path:
        return True
    return os.stat(path).st_size > min_file_size


def install_local_wheels(wheels_dir):
    """Find and install all wheels from specified directory"""
    if not os.path.exists(wheels_dir):
        return
    wheel_files = [os.path.join(wheels_dir, f) for f in os.listdir(wheels_dir) if f.lower().endswith(".whl")]
    if not wheel_files:
        return
    uvcompat.run(["uv", "pip", "install"] + wheel_files, check=True)


def patch_soundcard():
    """
    Search for soundcard/mediafoundation.py in .venv
    Prepend "if _ole32: " to "_ole32.CoUninitialize()" line while respecting indentation
    Search for soundcard/pulseaudio.py in .venv
    replace assert with proper exception
    """
    fprint("Patching soundcard")
    if not os.path.exists(".venv"):
        iprint(".venv dir not found")
        return

    # patch mediafoundation.py
    path = find_file_in_venv("soundcard", "mediafoundation.py")
    if not path:
        return
    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    pattern = re.compile(r"^(\s*)_ole32\.CoUninitialize\(\)")
    changed = False
    for num, line in enumerate(lines):
        match = re.match(pattern, line)
        if match:
            indent = match.group(1)
            lines[num] = f"{indent}if _ole32: _ole32.CoUninitialize()\n"
            changed = True
            break

    if changed:
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(lines)
        iprint(f"Patched file: {path}")
    else:
        iprint(f"Nothing to patch in file {path}")

    # patch pulseaudio.py
    path = find_file_in_venv("soundcard", "pulseaudio.py")
    if not path:
        return
    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    pattern = re.compile(r"^(\s*)assert self\._pa_context_get_state")
    changed = False
    for num, line in enumerate(lines):
        match = re.match(pattern, line)
        if match:
            indent = match.group(1)
            lines[num] = f"{indent}if self._pa_context_get_state(self.context) != _pa.PA_CONTEXT_READY:\n"
            lines.insert(num+1, f'{indent+"    "}raise RuntimeError("PulseAudio context not ready (no sound system?)")\n')
            changed = True
            break

    if changed:
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(lines)
        iprint(f"Patched file: {path}")
    else:
        iprint(f"Nothing to patch in file {path}")


def patch_pystray():
    """
    Search for pystray/_util/gtk.py in .venv
    Replace "finally: return False" in mainloop callback with "except Exception: pass" and "return False".
    """
    fprint("Patching pystray")
    if not os.path.exists(".venv"):
        iprint(".venv dir not found")
        return

    path = find_file_in_venv("pystray", "gtk.py", recurse=True)
    if not path:
        return
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = re.compile(r"(\n[ \t]*)finally:\s*\n[ \t]*return False\b")
    if pattern.search(content):   # \1 is indentation spaces and newline
        replacement = r"\1except:\1    pass\1return False"
        new_content = pattern.sub(replacement, content)
        new_content = pattern.sub(replacement, content)
        with open(path, "w", encoding="utf-8") as f:
            f.write(new_content)
        iprint(f"Patched file: {path}")
    else:
        iprint(f"Nothing to patch in file {path}")


def patch_pygobject():
    """
    Search for gi/_enum.py in .venv and defer `from . import _gi` to avoid a circular import in nuitka binary.
    Temoraty fix for https://github.com/Nuitka/Nuitka/issues/4198
    """
    if sys.platform == "win32":
        return
    fprint("Patching pygobject")
    if not os.path.exists(".venv"):
        return
    path = find_file_in_venv("gi", "_enum.py", recurse=False)
    if not path:
        return
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    if "__module__ = _gi.__name__" not in content and "from . import _gi" not in content:
        return
    new_content = re.sub(r"\nfrom \. import _gi\s*\n+", "\n\n\n", content, count=1)
    new_content = new_content.replace("__module__ = _gi.__name__", '__module__ = "gi._gi"')
    new_content = re.sub(
        r'(if "__gtype__" not in enum_class\.__dict__:\n)([ \t]+)type_name =',
        r"\1\2from . import _gi\n\2type_name =",
        new_content, count=1,
    )
    new_content = re.sub(
        r'(if "__gtype__" not in flags_class\.__dict__:\n)([ \t]+)type_name =',
        r"\1\2from . import _gi\n\2type_name =",
        new_content, count=1,
    )
    if new_content != content:
        with open(path, "w", encoding="utf-8") as f:
            f.write(new_content)


def compress_emoji():
    """Compress emoji dict"""
    fprint("Compressing emoji data")
    json_path_in = os.path.join("endcord", "emoji.json")
    json_path_out = os.path.join("build", "emoji.json")
    if not os.path.exists(json_path_in):
        iprint("emoji.json not found")
        return None
    if not os.path.exists("build"):
        os.makedirs("build", exist_ok=True)
    with open(json_path_in, "r", encoding="utf-8") as f:
        data = json.load(f)
    with open(json_path_out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=None, separators=(",", ":"))
    return json_path_out


def toggle_windowed(check_only=False):
    """Toggle windowed mode"""
    have_gtk = ensure_gtk()
    if not have_gtk:
        return

    whitelist = ("endcord" + os.sep, "endcord_cython" + os.sep, "main.py")
    file_list = []
    for path, subdirs, files in os.walk(os.getcwd()):
        subdirs[:] = [d for d in subdirs if not d.startswith(".")]
        for name in files:
            file_path = os.path.join(path, name)
            file_relpath = os.path.relpath(file_path)
            if not name.startswith(".") and (file_path.endswith(".py") or file_path.endswith(".pyx")) and any(x in file_relpath for x in whitelist):
                file_list.append(file_path)
    enable = False
    for path in file_list:
        # replace imports
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        changed = False
        for num, line in enumerate(lines):
            if line.startswith("import curses"):
                lines[num] = "from endcord import gtkcurses as curses\n"
                changed = True
                enable = True
            elif line.startswith("from endcord import gtkcurses as curses"):
                lines[num] = "import curses\n"
                changed = True
                enable = False
            elif line.startswith("from endcord import terminal_utils as terminal_utils"):
                lines[num] = "from endcord import gtkcurses as terminal_utils\n"
                changed = True
            elif line.startswith("from endcord import gtkcurses as terminal_utils"):
                lines[num] = "from endcord import terminal_utils as terminal_utils\n"
                changed = True
            if num > 100:
                break
        if changed and not check_only:
            with open(path, "w", encoding="utf-8") as f:
                f.writelines(lines)
    if check_only:
        return not enable

    # backup cython binaries
    if enable:
        bins = get_cython_bins(directory="endcord_cython")
        if bins:
            for binary in bins:
                try:
                    importlib.import_module("endcord_cython." + binary.split(".")[0])
                except ImportError:
                    pass
            if "curses" in sys.modules:
                for file in bins:
                    old_name = os.path.join("endcord_cython", file)
                    new_name = os.path.join("endcord_cython", "bkp_" + file)
                    if os.path.exists(new_name):
                        os.remove(new_name)
                    os.rename(old_name, new_name)
    else:
        bins = get_cython_bins(directory="endcord_cython", startswith="bkp_")
        if bins:
            error = False
            for binary in bins:
                try:
                    importlib.import_module("endcord_cython." + binary.split(".")[0])
                except ImportError:
                    error = True
                    break
            if "curses" in sys.modules or error:
                for file in bins:
                    old_name = os.path.join("endcord_cython", file)
                    new_name = os.path.join("endcord_cython", file[4:])
                    if os.path.exists(new_name):
                        os.remove(new_name)
                    os.rename(old_name, new_name)

    # toggle dependencies
    if enable:
        uvcompat.run(["uv", "pip", "install"] + WINDOWED_DEPS, check=True)
        patch_pystray()
        if sys.platform == "win32":
            install_local_wheels(have_gtk)
        download_font("https://github.com/adobe-fonts/source-code-pro/blob/release/TTF/SourceCodePro-Regular.ttf", "endcord")
        fprint("Windowed mode enabled!")
    else:
        uvcompat.run(["uv", "pip", "uninstall"] + load_build_config().get("windowed_deps", []), check=True)
        if os.path.exists("./endcord/SourceCodePro-Regular.ttf"):
            os.remove("./endcord/SourceCodePro-Regular.ttf")
        fprint("Windowed mode disabled!")
    return not enable


def enable_extensions(enable=True, check_only=False, silent=False):
    """"Enable/disable extensions support in the code"""
    for path in ("./endcord/app.py", "./endcord/profile_manager.py"):
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        changed = False
        for num, line in enumerate(lines):
            if line.startswith("ENABLE_EXTENSIONS = "):
                if "True" in line and enable:
                    break
                elif "False" in line and not enable:
                    break
                lines[num] = f"ENABLE_EXTENSIONS = {bool(enable)}\n"
                changed = True
                break
        if changed and not check_only:
            with open(path, "w", encoding="utf-8") as f:
                f.writelines(lines)
    if not check_only and not silent:
        fprint(f"Extensions are {"enabled" if enable else "disabled"}!")


def download_font(url, save_dir):
    """Download font to current dir from given url"""
    import urllib.request
    from urllib.parse import urlparse
    if "github.com" in url and "/blob/" in url:
        url = url.replace("github.com", "raw.githubusercontent.com").replace("/blob/", "/")
    parsed_url = urlparse(url)
    save_path = os.path.join(save_dir, os.path.basename(parsed_url.path))
    if not os.path.exists(save_path):
        urllib.request.urlretrieve(url, save_path)


def setup_compiler(clang, clear=False, overwrite=False, cflags=[], ldflags=[], cxxflags=[], safe=False, lld=True, exclude=True):
    """Set compiler and its flags in environment variables"""
    if clang:
        os.environ["CC"] = "clang"
        os.environ["CXX"] = "clang++"
        if shutil.which("lld") and clang and lld:
            os.environ["LD"] = "lld"
    if clear:
        os.environ["CFLAGS"] = CFLAGS_OLD
        os.environ["CXXFLAGS"] = CXXFLAGS_OLD
        os.environ["LDFLAGS"] = LDFLAGS_OLD
        return [], [], []
    unsafe_flags = UNSAFE_FLAGS
    if sys.platform == "win32" and not clang:   # unsupported flags in cl
        unsafe_flags += ["-g0", "-O3", "-mtune=generic", "-fno-semantic-interposition", "-fno-strict-overflow"]
        safe = True
    skip_mtune = "-mtune=" in CFLAGS_OLD
    custom_cflags = [item for item in CUSTOM_CFLAGS if item not in unsafe_flags and not (skip_mtune and item.startswith("-mtune"))] if safe else CUSTOM_CFLAGS
    custom_ldflgs = [item for item in CUSTOM_LDFLAGS if "exclude-libs" not in item] if not exclude else CUSTOM_LDFLAGS
    cflags = ([] if overwrite else CFLAGS_OLD.split(" ")) + custom_cflags + cflags
    cxxflags = ([] if overwrite else CXXFLAGS_OLD.split(" ")) + CUSTOM_CXXFLAGS + cxxflags
    ldflags = ([] if overwrite else LDFLAGS_OLD.split(" ")) + custom_ldflgs + ldflags
    if shutil.which("lld") and clang and lld:
        ldflags.append("-fuse-ld=lld")
    os.environ["CFLAGS"] = " ".join(cflags)
    os.environ["CXXFLAGS"] = " ".join(cxxflags)
    os.environ["LDFLAGS"] = " ".join(ldflags)
    if not lld:
        os.environ["LD"] = ""
    return cflags, cxxflags, ldflags


def ensure_custom_python(safe, clang, curses):
    """Check if current python is custom built, setup env or build it if not"""
    minor = PYTHON_LAST_SAFE if safe else PYTHON_MAX_MINOR
    version = f"{PYTHON_MAJOR}.{minor}.{PYTHON_PATCH}"
    if not check_deps("_bz2"):
        return
    if os.path.exists(".cpython") and os.path.exists(f".cpython/bin/python{PYTHON_MAJOR}.{version.split(".")[1]}"):
        if uvcompat.in_env():
            if os.environ.get("_CUSTOM_PYTHON_CHECKED"):
                fprint("Failed starting custom python build, delete .cpython dir and try again")
                sys.exit(1)
            os.environ["_CUSTOM_PYTHON_CHECKED"] = "1"
            uvcompat.run(["uv", "venv", "--clear", "--python", f".cpython/bin/python{PYTHON_MAJOR}.{minor}"], check=True)
        uvcompat.execvp("uv", ["uv", "run", *sys.argv])
        sys.exit(0)
    else:
        build_custom_python(version, clang, curses)


def build_custom_python(version, clang, curses):
    """Build custom Pyhon in .cpython dir"""
    fprint("Building custom Python")
    cmd = ["/bin/bash", "tools/build_python.sh", version, "clang" if clang else "None", "curses" if curses else "None"]
    if CURSES_TAG:
        cmd.append(CURSES_TAG)
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    line = None
    first = True
    built_curses = not curses
    downloading = True
    for line in process.stdout:
        # print(line.strip("\n"))
        if len(line) > 100:
            continue
        if not built_curses:
            if line.startswith("Building ncurses"):
                curses = line.strip().split(" ")[-1].replace("_", ".")
            elif downloading and "Length" in line and "[application/" in line:
                curses_size = line.split("(")[1].split(")")[0] if "(" in line else "unknown size"
                downloading = False
                iprint(f"Downloading ncurses-{curses}.tar.gz ({curses_size})")
            elif "checking build system type" in line:
                iprint("Compiling ncurses shared library")
            elif line.startswith("Building Python"):
                built_curses = True
                downloading = True
            continue
        elif downloading and "Length" in line and "[application/" in line:
            python_size = line.split("(")[1].split(")")[0] if "(" in line else "unknown size"
            downloading = False
            iprint(f"Downloading Python-{version}.tgz ({python_size})")
        elif "checking build system type" in line:
            iprint("Configuring build system")
        elif "Building with support for profile generation" in line:
            iprint("Compiling instrumented binaries")
        elif "run the profile task to generate the profile information" in line:
            iprint("Running tests to generate profile data")
        elif "Rebuilding with profile guided optimizations:" in line and first:
            first = False
            iprint("Recompiling with profile guided optimizations")
    process.wait()
    if process.returncode != 0:
        if line:
            iprint(line.strip())
        raise subprocess.CalledProcessError(process.returncode, cmd)


def run_pip_build_command(command):
    """Run pip command to build sdist package with selected printed lines"""
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    line = None
    package_name = "package"
    for line in process.stdout:
        # print(line.strip("\n"))
        if "Downloading" in line:
            package_name = line.strip().split(" ")[1].split(".tar")[0]
            iprint(line.strip())
        elif "Preparing metadata" in line and "started" in line.lower():
            iprint(f"Building {package_name}")
        elif "Successfully installed" in line:
            iprint(line.strip())
    process.wait()
    if process.returncode != 0:
        if line:
            iprint(line.strip())
        raise subprocess.CalledProcessError(process.returncode, command)


def build_generic_package(package, clang, safe=False):
    """Build any python C compiled package with custom compiler args to reduce final binary size"""
    if sys.platform != "linux":
        return
    fprint(f"Building {package} with custom compiler args")
    setup_compiler(clang, safe=safe)
    uvcompat.run(["uv", "-q", "pip", "install", "pip"], check=True)   # because uv wont work with --config-settings as it should
    try:
        python = ".venv/bin/python" if sys.platform != "win32" else r".venv\Scripts\python.exe"
        subprocess.run([python, "-m", "pip", "uninstall", "--yes", package], check=False, capture_output=True)
        run_pip_build_command([python, "-m", "pip", "install", "--no-cache-dir", "--no-binary=:all:", package])
    except subprocess.CalledProcessError as e:   # fallback
        iprint(e)
        fprint(f"Failed building {package}, falling back to default prebuilt version", color=RED, prefix="")
        uvcompat.run(["uv", "-q", "pip", "install", package], check=True)
    uvcompat.run(["uv", "-q", "pip", "uninstall", "pip"], check=True)


def build_numpy_lite(clang):
    """Build numpy without openblass to reduce final binary size"""
    if sys.platform != "linux":
        fprint("Skipping numpy-lite (no openblas) building on non-linux platforms")
        return
    fprint("Building numpy-lite (no openblas) with custom compiler args")
    check_openblas_cmd = [
        "uv", "run", "python", "-c",
        "import numpy; print(int(numpy.__config__.show_config('dicts')['Build Dependencies']['blas'].get('found', False)))",
    ]   # check if numpy without blas is not already installed
    value = uvcompat.run(check_openblas_cmd, capture_output=True, text=True, check=False).stdout.strip()
    if not value or not int(value):
        iprint("Numpy-lite (no openblas) is already built locally")
        return
    setup_compiler(clang)
    uvcompat.run(["uv", "-q", "pip", "install", "pip"], check=True, capture_output=True)   # because uv wont work with --config-settings as it should
    try:
        python = ".venv/bin/python" if sys.platform != "win32" else r".venv\Scripts\python.exe"
        subprocess.run([python, "-m", "pip", "uninstall", "--yes", "numpy"], check=False, capture_output=True)
        run_pip_build_command([
            python, "-m", "pip", "install", "numpy",
            "--no-cache-dir",
            "--no-binary=:all:",
            "--config-settings=setup-args=-Dblas=none",
            "--config-settings=setup-args=-Dlapack=none",
            "--config-settings=setup-args=-Dallow-noblas=true",
        ])
    except subprocess.CalledProcessError as e:   # fallback
        print(e)
        fprint("Failed building numpy-lite, faling back to default numpy", color=RED, prefix="")
        uvcompat.run(["uv", "-q", "pip", "install", "numpy"], check=True)
    value = uvcompat.run(check_openblas_cmd, capture_output=True, text=True, check=False).stdout.strip()
    if value and int(value):
        iprint("Verification failed: numpy after building is still linked to openblas!", color=RED)
    uvcompat.run(["uv", "-q", "pip", "uninstall", "pip"], check=True, capture_output=True)


def build_rnnoise(clang):
    """Build rnnoise library and move it to ./endcord"""
    fprint("Building RNNoise with custom compiler args")
    if any(
        os.path.exists(os.path.join("endcord", filename))
        for filename in ("librnnoise.so", "librnnoise.dll", "librnnoise.dylib")
    ):
        iprint("RNNoise is already built")
        return
    for dep in ("autoreconf", "make"):
        if not shutil.which(dep):
            iprint(f"{dep} is missing", color=RED)
    os.makedirs("build", exist_ok=True)
    setup_compiler(clang)
    from tools.build_rnnoise import build_rnnoise
    try:
        lib_path = build_rnnoise("build", build_config.get("rnnoise_tag", "v0.2"), avx2=check_avx2())
    except Exception as e:
        iprint(f"Error building RNNoise: {e}")
        return
    if lib_path and os.path.exists(lib_path):
        shutil.copy2(lib_path, os.path.join("endcord", os.path.basename(lib_path)))
    else:
        iprint("Failed building RNNoise")


def build_libopus(clang):
    """Build opus library and move it to ./endcord"""
    fprint("Building libopus with custom compiler args")
    if any(
        os.path.exists(os.path.join("endcord", filename))
        for filename in ("libopus.so", "libopus.dll", "libopus.dylib")
    ):
        iprint("Libopus is already built")
        return
    if not shutil.which("make") and not shutil.which("cmake"):
        iprint("Cant build libopus: make/cmake is missing", color=RED)
    os.makedirs("build", exist_ok=True)
    setup_compiler(clang, lld=False)
    from tools.build_libopus import build_libopus
    try:
        lib_path = build_libopus("build", build_config.get("libopus_ver", "1.5.2"))
    except Exception as e:
        iprint(f"Error building libopus: {e}")
        return
    if lib_path and os.path.exists(lib_path):
        shutil.copy2(lib_path, os.path.join("endcord", os.path.basename(lib_path)))
    else:
        iprint("Failed building libopus")


def build_cython(clang, mingw):
    """Build cython extensions"""
    clang = clang or os.environ.get("CC") == "clang"
    fprint(f"Compiling cython code with {"clang" if clang else "gcc"}{("mingw") if mingw else ""}")
    setup_compiler(clang, clear=True)
    cmd = ["uv", "run", "setup.py", "build_ext", "--inplace"]
    if mingw and sys.platform == "win32":
        cmd.append("--compiler=mingw32")   # covers mingw 32 and 64

    # run process with control of stdout
    process = uvcompat.popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    for line in process.stdout:
        line_clean = line.rstrip("\n")
        if len(line_clean) < 100 and not any(s in line_clean for s in ("Cythonizing", "Compiling", "creating", "  warn(", "build_ext")):
            iprint(line_clean.capitalize())
    process.wait()
    if process.returncode != 0:
        raise subprocess.CalledProcessError(process.returncode, cmd)

    files = [f for f in os.listdir("endcord_cython") if f.endswith(".c")]
    for f in files:
        os.remove(os.path.join("endcord_cython", f))
    shutil.rmtree("build")


def build_with_pyinstaller(level, onedir, print_cmd=False):
    """Build with pyinstaller"""
    windowed = toggle_windowed(check_only=True)
    app_name = APP_NAME if level == "FULL" else f"{APP_NAME}-{level.lower()}"
    if windowed:
        app_name = f"{app_name}-gui"
    emoji_path = compress_emoji() if not print_cmd else "endcord/emoji.json"
    if not print_cmd and level in ("FULL", "MEDIUM"):
        build_libopus(clang)

    mode = "--onedir" if onedir else "--onefile"
    hidden_imports = ["--hidden-import=uuid"]
    exclude_imports = [
        "--exclude-module=cython",
        "--exclude-module=zstandard",
    ]
    package_data = []
    add_data = []
    if level not in ("MINI", "MICRO"):
        package_data += ["--collect-data=soundcard"]

    rnnoise = get_rplative_lib("rnnoise")
    libopus = get_rplative_lib("libopus")
    if rnnoise:
        add_data += [f"--add-binary={rnnoise}{";" if sys.platform == "win32" else ":"}endcord"]
    if libopus:
        add_data += [f"--add-binary={libopus}{";" if sys.platform == "win32" else ":"}endcord"]
    options = []

    # platform-specific
    if sys.platform == "linux":
        if level not in ("MINI", "MICRO"):
            hidden_imports += ["--hidden-import=soundcard.pulseaudio"]
        add_data += [f"--add-data={emoji_path}:."]
    elif sys.platform == "win32":
        if not windowed:
            options += ["--console"]
        hidden_imports += ["--hidden-import=win32timezone"]
        add_data += [f"--add-data={emoji_path};."]
    elif sys.platform == "darwin":
        options += []
        package_data += ["--collect-data=certifi"]
        add_data += [f"--add-data={emoji_path}:."]

    # prepare command and run it
    cmd = [
        "uv", "run", "python", "-m", "PyInstaller",
        mode,
        *hidden_imports,
        *exclude_imports,
        *package_data,
        *add_data,
        *options,
        "--noconfirm",
        "--clean",
        f"--name={app_name}",
        "main.py",
    ]
    cmd = [arg for arg in cmd if arg != ""]
    if print_cmd:
        print(" ".join(cmd))
        sys.exit(0)
    fprint("Starting pyinstaller")
    try:
        uvcompat.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        fprint(f"Build failed: {e}", color=RED, prefix="", file=sys.stderr)
        sys.exit(e.returncode)

    # cleanup
    fprint("Cleaning up")
    try:
        os.remove(f"{app_name}.spec")
        shutil.rmtree("build")
    except FileNotFoundError:
        pass
    fprint(f"Finished building {app_name}")


def build_with_nuitka(level, onedir, clang, mingw, compile_deps, print_cmd=False):
    """Build with nuitka"""
    clang = clang or os.environ.get("CC") == "clang"
    windowed = toggle_windowed(check_only=True)
    app_name = APP_NAME if level == "FULL" else f"{APP_NAME}-{level.lower()}"
    if windowed:
        app_name = f"{app_name}-gui"
    emoji_path = compress_emoji() if not print_cmd else "endcord/emoji.json"
    if not print_cmd:
        if compile_deps and level not in ("MINI", "MICRO"):
            build_numpy_lite(clang)
            if check_venv_file_size("Crypto", "_chacha", 20000):
                build_generic_package("pycryptodome", clang, safe=True)
            else:
                fprint("Building pycryptodome with custom compiler args")
                iprint("Pycryptodome is already built locally")
            if level == "FULL":
                if check_venv_file_size("nacl", "_sodium.", 1000000):
                    build_generic_package("pynacl", clang)
                else:
                    fprint("Building pycryptodome with custom compiler args")
                    iprint("PyNaCl is already built locally")
        if level in ("FULL", "MEDIUM"):
            build_libopus(clang)
        patch_soundcard()
    static_python = False   # might be useful with custom python build
    if sys.platform == "win32":
        generate_ico("tools/icons/endcord.png")

    mode = "standalone" if onedir else "onefile"
    compiler = ""
    if clang:
        compiler = "--clang"
    elif mingw:
        compiler = "--mingw64"
    python_flags = ["no_asserts", "no_docstrings", "no_site", "no_warnings", "no_unraisable"]   # no_annotations
    hidden_imports = ["uuid"]
    exclude_imports = ["cython", "tkinter", "zstandard"]
    package_data = []
    add_data = [f"--include-data-files={emoji_path}=emoji.json"]
    if windowed:
        add_data += [
            "--include-data-files=endcord/SourceCodePro-Regular.ttf=SourceCodePro-Regular.ttf",
            "--include-data-files=tools/icons/endcord-tray.png=icons/endcord-tray.png",
            "--include-data-files=tools/icons/endcord-tray-mention.png=icons/endcord-tray-mention.png",
        ]

    rnnoise = get_rplative_lib("rnnoise")
    libopus = get_rplative_lib("libopus")
    if rnnoise:
        add_data += [f"--include-data-files={rnnoise}={rnnoise}"]
    if libopus:
        add_data += [f"--include-data-files={libopus}={libopus}"]

    setup_compiler(clang, exclude=False)

    # options
    options = []
    if level == "FULL":
        hidden_imports += ["av.sidedata.encparams", "av.utils", "av._cyutil"]
    if level not in ("MINI", "MICRO"):
        package_data += ["soundcard"]
    if windowed:
        options += ["--gi-version=Gtk=3.0", "--gi-version=Gdk=3.0"]
        patch_pygobject()

    # platform-specific
    if sys.platform == "linux":
        if windowed:
            options += ["--include-package=gi._enum"]
            hidden_imports += ["ctypes.util"]
    elif sys.platform == "win32":
        options += ["--assume-yes-for-downloads"]
        if os.path.exists("tools/icons/endcord.ico"):
            options += ["--windows-icon-from-ico=tools/icons/endcord.ico"]
        if windowed:
            add_data += [
                "--include-data-dir=.gtk/lib=gtk/lib",
                "--include-raw-dir=.gtk/bin=gtk/bin",
            ]
            options += [
                "--windows-console-mode=disable",
                "--no-deployment-flag=gi-runtime-namespaces",
            ]
        hidden_imports += [
            "winrt.windows.foundation",
            "winrt.windows.ui.notifications",
            "winrt.windows.data.xml.dom",
            "win32timezone",
         ]
        package_data += ["winrt"]
    elif sys.platform == "darwin":
        if not windowed:
            options += ["--macos-app-console-mode=force"]
        options += [
            f"--macos-app-name={APP_NAME}",
            f"--macos-app-version={get_version_number()}",
            "--macos-app-protected-resource=NSMicrophoneUsageDescription:Microphone access for voice calls",
        ]
        package_data += ["certifi:cacerts.pem"]

    # prepare command and run it
    cmd = [
        "uv", "run", "python", "-m", "nuitka",
        f"--mode={mode}",
        compiler,
        *options,
        *add_data,
        "--python-flag=" + ",".join(python_flags),
        "--include-module=" + ",".join(hidden_imports),
        "--nofollow-import-to=" + ",".join(exclude_imports),
        "--include-package-data=" + ",".join(package_data),
        "--experimental=no-module-globals-deleted",
        "--static-libpython=yes" if static_python else "",
        "--no-deployment-flag=self-execution",   # -c and -m flags are safely handled by argparser
        "--no-prefer-source-code",
        "--onefile-tempdir-spec={TEMP}/endcord_{PID}",
        "--company-name=SparkLost",
        f"--product-name={APP_NAME}",
        f"--file-version={APP_VERSION}", f"--product-version={APP_VERSION}",
        f"--copyright=Copyright (C) 2025-{datetime.now().year} SparkLost",
        "--remove-output",
        "--output-dir=dist",
        f"--output-filename={app_name}",
        "main.py",
    ]
    cmd = [arg for arg in cmd if arg != ""]
    if print_cmd:
        print(" ".join(cmd))
        sys.exit(0)
    fprint("Starting nuitka")
    try:
        uvcompat.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        fprint(f"Build failed: {e}", color=RED, prefix="", file=sys.stderr)
        sys.exit(e.returncode)

    # cleanup
    fprint("Cleaning up")
    try:
        shutil.rmtree("build")
    except FileNotFoundError:
        pass
    fprint(f"Finished building {app_name}")


def parser():
    """Setup argument parser for CLI"""
    parser = argparse.ArgumentParser(
        prog="build.py",
        description=f"build script for {APP_NAME}",
        formatter_class=argparse.RawTextHelpFormatter,
        add_help=False,
    )
    parser.suggest_on_error = True
    parser._positionals.title = "arguments"
    parser.add_argument(
        "--nuitka",
        action="store_true",
        help="build with nuitka, takes a long time, but more optimized executable",
    )
    parser.add_argument(
        "--noclang",
        action="store_true",
        help="script prefers clang if its installed, set this to not use it, or change CC and LD env vars",
    )
    parser.add_argument(
        "--level",
        type=str,
        default="FULL",
        choices=["FULL", "MEDIUM", "LITE", "MINI", "MICRO"],
        help=(
            'Change environment to build a specified level of endcord. Options:\n'
            '  "FULL"   - Has media and video stream support\n'
            '  "MEDIUM" - Has call support, no media support, but can display images\n'
            '  "LITE"   - No image, media, nor call support\n'
            '  "MINI"   - like LITE, no sound unless paplay/pw-cat exist, no voice recording\n'
            '  "MICRO"  - Max compatibility on legacy/weird systems, no QR code and email login'
        ),
    )
    parser.add_argument(
        "--onedir",
        action="store_true",
        help="build into directory instead single executable",
    )
    parser.add_argument(
        "--custom-python",
        action="store_true",
        help="build and use python with custom settings, will reduce final binary size, only for linux",
    )
    parser.add_argument(
        "--nocython",
        action="store_true",
        help="build without compiling cython code",
    )
    parser.add_argument(
        "--nocompile-deps",
        action="store_true",
        help="do not compile dependencies with custom compiler flags (compiled only in nuitka mode)",
    )
    parser.add_argument(
        "--mingw",
        action="store_true",
        help="use mingw instead msvc on windows, has no effect on Linux and macOS or with --clang flag",
    )
    parser.add_argument(
        "--bundle-rnnoise",
        action="store_true",
        help="Build RNNoise library and include it in endcord binary, only has effect in FULL level",
    )
    parser.add_argument(
        "--toggle-windowed",
        action="store_true",
        help="toggle windowed mode and exit",
    )
    parser.add_argument(
        "--freethreaded",
        action="store_true",
        help="build with freethreaded python, will noticeably improve terminal media player performance at the cost of much larger binary",
    )
    parser.add_argument(
        "--safe",
        action="store_true",
        help=f"Use python 3.{PYTHON_LAST_SAFE} which is known to build endcord without any issues (disables --custom-python)",
    )
    parser.add_argument(
        "--nobuild",
        action="store_true",
        help="only configure environment, but dont build endcord",
    )
    parser.add_argument(
        "--disable-extensions",
        action="store_true",
        help="disable extensions support in the code, overriding option in the config",
    )
    parser.add_argument(
        "--clean-uv",
        action="store_true",
        help="dont store any uv cache and python to the system, keep it in project dir",
    )
    parser.add_argument(
        "--print-cmd",
        action="store_true",
        help="print build command for nuitka or pyinstaller and exit, without configuring any environment",
    )
    parser.add_argument(
        "--run",
        action="store_true",
        help="run main.py in the environment instead of building, all arguments after --run are passed to it",
    )
    parser.add_argument(
        "--build-licenses",
        action="store_true",
        help="build file containing licenses from all used third party libraries",
    )
    parser.add_argument(
        "-h", "--help",
        action="help",
        default=argparse.SUPPRESS,
        help="show this help message and exit",
    )
    argv = sys.argv[1:]
    run_args = []
    if "--run" in argv:   # everything after --run goes to main.py
        index = argv.index("--run")
        argv, run_args = argv[:index + 1], argv[index + 1:]
    args = parser.parse_args(argv)
    args.run_args = run_args
    return args


if __name__ == "__main__":
    args = parser()
    clang = not args.noclang and not args.mingw and shutil.which("clang")
    compile_deps = not args.nocompile_deps

    if args.nuitka:
        check_patchelf()

    if args.print_cmd:
        if args.nuitka:
            build_with_nuitka(args.level, args.onedir, clang, args.mingw, print_cmd=True)
        else:
            build_with_pyinstaller(args.level, args.onedir, print_cmd=True)
        sys.exit(0)

    if os.path.exists("build"):   # ensure clean build env
        shutil.rmtree("build")

    if not os.environ.get("FIRST_RUN"):
        if not args.run:
            print_env_info()
        os.environ["FIRST_RUN"] = get_nice_python_version()
    elif os.environ["FIRST_RUN"] != get_nice_python_version() and not args.run:
        fprint(f"Switched to Python {get_nice_python_version()}")

    if args.clean_uv:
        os.environ["UV_PYTHON_INSTALL_DIR"] = "./.python"
        os.environ["UV_NO_CACHE"] = "1"

    if clang and not (shutil.which("lld") or shutil.which("lf.lld") or shutil.which("lld")):
        fprint("WARNING: lld is not found on system, consider installing it", color=RED)

    if args.custom_python:
        ensure_custom_python(args.safe, clang, compile_deps)

    if check_python():
        version, freethreaded = ensure_python(args.freethreaded, args.safe)
        if version:
            uvcompat.execvp("uv", ["uv", "run", "--no-sync", "-p", version, *sys.argv] + (["--freethreaded"] if freethreaded else []))
        else:
            uvcompat.execvp("uv", ["uv", "run", "--no-sync", *sys.argv])
        sys.exit(0)

    if args.freethreaded:
        force_ujson()

    if args.toggle_windowed:
        toggle_windowed()
        sys.exit(0)
    setup_dependencies(args.level, not args.nobuild, silent=args.run)

    windowed = toggle_windowed(check_only=True)
    if windowed:
        uvcompat.run(["uv", "pip", "install"] + WINDOWED_DEPS, check=True)
        if sys.platform == "win32":
            install_local_wheels(ensure_gtk())
        fprint("Windowed mode enabled!")

    enable_extensions(enable=(not args.disable_extensions), silent=args.run)

    if args.run:
        try:
            sys.exit(subprocess.run([sys.executable, "main.py", *args.run_args], check=False).returncode)
        except KeyboardInterrupt:
            sys.exit(0)

    if sys.platform not in ("linux", "win32", "darwin"):
        fprint(f"This platform is not supported: {sys.platform}", color=RED, prefix="", file=sys.stderr)
        sys.exit(1)

    if CFLAGS_OLD or LDFLAGS_OLD:
        fprint("System environment variables:")
        iprint(f'CFLAGS="{CFLAGS_OLD}"')
        iprint(f'LDFLAGS="{LDFLAGS_OLD}"')

    if args.nocython:
        bins = get_cython_bins(directory="endcord_cython")
        for file in bins:
            os.remove(os.path.join("endcord_cython", file))
        fprint("Deleted compiled cython extensions")
    elif not args.nobuild:
        try:
            build_cython(clang, args.mingw)
        except Exception as e:
            fprint(f"Failed building cython extensions, error: {e}")

    if args.build_licenses:
        exclude = ["cython", "altgraph", "packaging", "pyinstaller", "pyinstaller-hooks-contrib", "packaging", "setuptools"]
        build_third_party_licenses(exclude)

    if not args.nobuild:
        if args.level == "FULL" and args.bundle_rnnoise:
            build_rnnoise(clang)
        if args.nuitka:
            build_with_nuitka(args.level, args.onedir, clang, args.mingw, compile_deps)
        else:
            build_with_pyinstaller(args.level, args.onedir)

    enable_extensions(enable=True, silent=True)

    sys.exit(0)
