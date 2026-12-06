# endcord - Copyright (C) 2025-2026 SparkLost. All Rights Reserved.
# Source-available under the Endcord License. See LICENSE for terms.
# Redistribution of modified versions is not permitted.

import curses
import importlib.util
import logging
import os
import shutil
import signal
import sys
import threading
import time
import traceback

if os.environ.get("ENDCORD_APP_NAME"):
    APP_NAME = str(os.environ.get("ENDCORD_APP_NAME"))
else:
    APP_NAME = "endcord"

from endcord import arg, config, defaults, peripherals, utils

VERSION = "1.6.1"
default_config_path = peripherals.config_path
log_path = peripherals.log_path
threading.stack_size(512 * 1024)
threading.excepthook = utils.thread_exception_handler
uses_gtkcurses = hasattr(curses, "GTKCURSES")
log_file_path = os.path.join(os.path.expanduser(log_path), APP_NAME + ".log")
run = True

if os.path.exists(log_file_path):
    shutil.copy2(log_file_path, log_file_path[:-4] + "-prev.log")
logger = logging
logging.basicConfig(
    level="INFO",
    filename=os.path.expanduser(log_file_path),
    encoding="utf-8",
    filemode="w",
    format="{asctime} - {levelname}\n  [{module}]: {message}\n",
    style="{",
    datefmt="%Y-%m-%d-%H:%M:%S",
)


def sigint_handler(_signum, _frame):
    """Handling Ctrl-C event"""
    try:
        # in case curses.wrapper doesnt restore terminal
        curses.nocbreak()
        curses.echo()
        curses.endwin()
    except curses.error:
        pass
    sys.exit(0)


def main(args):
    """Main function"""
    if not uses_gtkcurses and not args.headless:
        utils.ensure_terminal()
    config_path = args.config
    theme_path = args.theme
    if config_path:
        config_path = os.path.expanduser(config_path)
    config_data, gen_config, error = config.merge_configs(config_path, theme_path)
    if error:
        sys.exit(error)
    if sys.platform == "win32":
        defaults.keybindings.update(defaults.windows_override_keybindings)
    elif sys.platform == "darwin":
        defaults.keybindings.update(defaults.macos_override_keybindings)
    keybindings = config.load_keybindings(
        config_path,
        defaults.keybindings,
        section="keybindings",
        gen_config=gen_config,
    )
    command_bindings = config.load_keybindings(
        config_path,
        defaults.command_bindings,
        section="command_bindings",
        gen_config=gen_config,
        merge=True,
        lower=False,
    )
    if config_data["vim_mode"] or gen_config:
        vim_keybindings = config.load_keybindings(
            config_path,
            defaults.vim_mode_bindings,
            section="vim_mode_bindings",
            gen_config=gen_config,
        )
    if config_data["vim_mode"]:
        keybindings = config.merge_keybindings(keybindings, vim_keybindings, command_bindings)

    keybindings = config.normalize_keybindings(keybindings)

    os.environ["ESCDELAY"] = "25"   # 25ms
    if os.environ.get("TERM", "") == "linux" or os.environ.get("TERM", "").startswith("xterm"):   # for xterm-ghostty
        os.environ["REALTERM"] = os.environ["TERM"]
        os.environ["TERM"] = "xterm-256color"   # try to force 256-color mode
    utils.ensure_ssl_certificates()

    if args.colors:
        # import here for faster startup
        from endcord import color
        if uses_gtkcurses:
            curses.enable_tray = False
        color.color_palette(config_data)
        sys.exit(0)
    elif args.settings or args.settings_theme:
        from endcord import settings
        if uses_gtkcurses:
            curses.enable_tray = False
        if args.settings_theme:
            if config_data["theme_path"]:   # theme is in separate file
                config_data["config_path"] = config_data["theme_path"]
            settings.settings(config_data, defaults.theme, "Theme")
        else:
            settings.settings(config_data, defaults.settings, "Settings")
        sys.exit(0)
    elif args.doc:
        from endcord import documentation
        if uses_gtkcurses:
            curses.enable_tray = False
        documentation.documentation(config_data)
        sys.exit(0)
    elif args.keybinding:
        from endcord import keybinding_settings
        if uses_gtkcurses:
            curses.enable_tray = False
        keybinding_settings.bindings(config_data)
        sys.exit(0)
    elif args.extensions:
        from endcord import extension_manager
        if uses_gtkcurses:
            curses.enable_tray = False
        extension_manager.manage(config_data)
        sys.exit(0)
    elif args.vumeter:
        from endcord import vumeter
        vumeter.vumeter_runner(config_data)
        sys.exit(0)
    elif args.media:
        if not (
            importlib.util.find_spec("av") is not None and
            importlib.util.find_spec("PIL") is not None
        ):
            print("Terminal media player is not supported", file=sys.stderr)
            sys.exit(1)
        from endcord import media
        if uses_gtkcurses:
            curses.enable_tray = False
        try:
            media.runner(args.media, config_data, keybindings)
        except curses.error as e:
            if str(e) != "endwin() returned ERR":
                logger.error(traceback.format_exc())
                sys.exit("Curses error, see log for more info", file=sys.stderr)
        sys.exit(0)
    elif args.install_extension:
        from endcord import git
        _, text = git.install_extension(args.install_extension, cli=True)
        print(text)
        sys.exit(0)

    if args.proxy:
        config_data["proxy"] = args.proxy
    if args.debug or config_data["debug"]:
        logging.getLogger().setLevel(logging.DEBUG)

    from endcord import profile_manager
    logger.info(f"Started endcord {VERSION}")
    if args.token:
        host = args.host if args.host else config_data["custom_host"]
        profiles = {"selected": "default", "plaintext": [{"name": "default", "token": args.token, "time": int(time.time()), "host": host}], "keyring": []}
        proceed = True
    else:
        profiles_path = os.path.join(peripherals.config_path, "profiles.json")
        selected = args.profile if args.profile else None
        profiles, selected, proceed = profile_manager.manage(profiles_path, selected, config_data, args.host, args.manager)
        if not profiles:
            print("Token not provided in profile manager nor as argument", file=sys.stderr)
            utils.wait_term()
            sys.exit(0)
    if not proceed:
        sys.exit(0)

    try:
        from endcord import app
        endcord = app.Endcord
        if args.headless:
            endcord(None, config_data, keybindings, command_bindings, profiles, VERSION)
        else:
            curses.wrapper(endcord, config_data, keybindings, command_bindings, profiles, VERSION)
        if hasattr(app, "target_profile"):
            cmd = utils.remove_args(utils.get_executable(), "-a", "--manager", "-p", "--profile")
            os.execvp(cmd[0], cmd + ["--profile", app.target_profile])
    except curses.error as e:
        if str(e) == "endwin() returned ERR":
            if hasattr(app, "target_profile"):
                cmd = utils.remove_args(utils.get_executable(), "-a", "--manager", "-p", "--profile")
                os.execvp(cmd[0], cmd + ["--profile", app.target_profile])
        else:
            logger.error(traceback.format_exc())
            print("Curses error, see log for more info", file=sys.stderr)
            utils.wait_term()
    except SystemExit as e:
        if e.code:
            if utils.THREAD_EXCEPTION:
                exit_message = utils.THREAD_EXCEPTION
            else:
                exit_message = str(e.code)
            if e.code and "--manage" not in exit_message:
                logger.critical(f"Exit with message: {exit_message}")
                print(f"{exit_message}\nPlease report this error here:\nhttps://github.com/sparklost/endcord/issues\n", file=sys.stderr)
            else:
                logger.info(f"Exit with message: {exit_message}")
                print(f"{exit_message}", file=sys.stderr)
    except Exception as e:
        error = "".join(traceback.format_exception(type(e), e, e.__traceback__))
        logger.critical(f"Exit with error:\n{error}")
        print(f"{error}\nPlease report this error here:\nhttps://github.com/sparklost/endcord/issues\n", file=sys.stderr)
        utils.wait_term()
    sys.exit(0)


if __name__ == "__main__":
    level = utils.get_build_level(None, None, None).lower()
    args = arg.parser(APP_NAME, VERSION, default_config_path, log_path, level)
    signal.signal(signal.SIGINT, sigint_handler)
    main(args)
