# endcord - Copyright (C) 2025-2026 SparkLost. All Rights Reserved.
# Source-available under the Endcord License. See LICENSE for terms.
# Redistribution of modified versions is not permitted.

import curses
import importlib.util
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime

from endcord import peripherals, utils

if sys.platform == "win32":
    import pywintypes
    import win32cred
    BACKSPACE = 8
else:
    BACKSPACE = curses.KEY_BACKSPACE
if sys.platform.startswith("android"):
    sys.platform = "linux"
if "bsd" in sys.platform:
    sys.platform = "linux"

try:
    import __main__
    APP_NAME = __main__.APP_NAME   # set in main.py
except (AttributeError, NameError):
    APP_NAME = "endcord"

uses_gtkcurses = hasattr(curses, "GTKCURSES")
bordered = True
border_corners = "╭╰╮╯"

ENABLE_EXTENSIONS = True
HOST = "discord.com"
PART_HINT = "Enter to confirm, Esc to go back."
FULL_HINT = PART_HINT[:-1] + ", Up/Down to select."
CHECK_LOG = " Check log for more info."
MANAGER_TEXT = """ Select or add your profile here. See readme for more info.
 Or just press "Add" button. Use "--manager" flag to show this again."""
NO_KEYRING_TEXT = " Keyring is not installed or is not working properly, see log for more info."
NAME_PROMPT_TEXT = f""" Profile name is just an identifier for tokens for different accounts.
 Profiles are useful to quickly switch between multiple accounts.
 If you are going to use one account, type anything here, or leave it blank.
 If this profile name is same as other profile, the old one will be replaced.

 Host can be changed below, leave default unless you know what you are doing.
 Profile name can be typed/pasted here (with Ctrl+Shift+V on most terminals):





 {FULL_HINT}
"""
TOKEN_PROMPT_TEXT = f""" Token is required to access Discord through your account without logging-in.

 Obtaining your token:
 1. Open Discord in browser.
 2. Open developer tools ('F12' or 'Ctrl+Shift+I' on Chrome and Firefox).
 3. Go to the 'Network' tab then refresh the page.
 4. In the 'Filter URLs' text box, search 'discord.com/api'.
 5. Click on any filtered entry. On the right side, switch to 'Header' tab, look for 'Authorization'.
 6. Copy value of 'Authorization: ...' found under 'Request Headers' (right click -> Copy Value)
 7. This is your discord token. DO NOT SHARE IT!

 Token can be typed/pasted here (with Ctrl+Shift+V on most terminals):



 {PART_HINT}
"""
SOURCE_PROMPT_TEXT = (
    "Select where to save token:",
    "Keyring is secure encrypted storage provided by the OS - recommended,",
    "Plaintext means it will be saved as 'profiles.json' file in endcord config directory",
    "", "", "", "",
    FULL_HINT,
)
SOURCE_PROMPT_OPTIONS = ("Keyring", "Plaintext")
SELECT_LOGIN_TEXT = (
    "Select login method:",
    "", "", "", "", "",
    FULL_HINT,
)
LOGIN_OPTIONS = (
    "Paste token (safest)",
    "Email/phone number and password",
    "Scan QR code",
)
EMAIL_LOGIN_TEXT = f""" Login with your email/phone number and password.

 Credentials will never be saved to disk.
 They are only used to obtain token which will be stored for later use.
 WARNING: It is recommended to use "Paste token" method.
 Verify on github issues and with other custom clients that there are no recent
 reports of discord banning accounts for using login with email.
 If using phone number, it must be E.164-formatted (the one with + at the start).





 {FULL_HINT}
"""
UNABLE_LOGIN_TEXT = "Unable to login:"
ANY_KEY_TEXT = "Press any key to go back."
SMS_PROMPT_TEXT = f"""SMS with verification code has been sent to:

Enter the code here to verify your login.



 {PART_HINT}
"""
EMAIL_PROMPT_TEXT = f"""Email with verification code has been sent to:

Enter the code here to verify your login.



 {PART_HINT}
"""
FAILED_AUTH_IP_TEXT = ("Failed to authorize this IP address." + CHECK_LOG, "", ANY_KEY_TEXT)
NETWORK_ERROR_TEXT = ("Network error occurred.", "", ANY_KEY_TEXT)
SELECT_MFA_TEXT = (
    "Select multi-factor authentication method:",
    "", "", "", "",
    FULL_HINT,
)
TOTP_PROMPT_TEXT = f""" Enter the code from your TOTP authenticator app here.



 {PART_HINT}
"""
CAPTCHA_REQUIRED_TEXT = (UNABLE_LOGIN_TEXT, "Captcha is required.", "Login with official client first over this IP, then try again.", "", ANY_KEY_TEXT)
FAILED_AUTH_INIT_TEXT = ("Failed starting authentication gateway.", 'Either use "Paste token" method or use endcord level=MINI or above.', "", ANY_KEY_TEXT)
logger = logging.getLogger(__name__)


def patch_texts(n):
    """Ensure there is constant number of spaces to all lines in text constants"""
    global MANAGER_TEXT, NO_KEYRING_TEXT
    MANAGER_TEXT = "\n".join((" " * n) + line.lstrip(" ") for line in MANAGER_TEXT.split("\n"))
    NO_KEYRING_TEXT = "\n".join((" " * n) + line.lstrip(" ") for line in NO_KEYRING_TEXT.split("\n"))


def setup_secret_service():
    """Check if secret-tool can be run, and if not, setup secret service daemon running on dbus"""
    try:
        # ensure dbus is running
        if "DBUS_SESSION_BUS_ADDRESS" not in os.environ:
            if not shutil.which("dbus-launch"):
                logger.warning("Cant use keyring: 'dbus' package is not installed")
                return False
            output = subprocess.check_output(["dbus-launch"]).decode()
            for line in output.strip().splitlines():
                if "=" in line:
                    key, value = line.strip().split("=", 1)
                    os.environ[key] = value

        # ensure secret service is running
        result = subprocess.run(
            ["secret-tool", "lookup", "service", "keyring-check"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            check=False,
        )
        if "not activatable" in result.stderr.decode():
            logger.warning("Cant use keyring: failed to start Secret Service Provider daemon, it is probably not installed")
            return False

    except subprocess.CalledProcessError:
        logger.warning("Cant use keyring: failed to start Secret Service Provider")
        return False

    return True


def load_secret():
    """Try to load profiles from system keyring"""
    if sys.platform == "linux":
        try:
            result = subprocess.run([
                "secret-tool", "lookup",
                "service", APP_NAME,
                ], capture_output=True, text=True, check=True,
            )
            return result.stdout.strip()
        except subprocess.CalledProcessError:
            return "[]"

    if sys.platform == "win32":
        try:
            cred = win32cred.CredRead(
                f"{APP_NAME} profiles",
                win32cred.CRED_TYPE_GENERIC,
            )
            return str(cred["CredentialBlob"].decode("utf-16le"))
        except pywintypes.error:
            return "[]"

    if sys.platform == "darwin":
        try:
            result = subprocess.run([
                "security", "find-generic-password",
                "-s", APP_NAME,
                "-w",
                ], capture_output=True, text=True, check=True,
            )
            return result.stdout.strip()
        except subprocess.CalledProcessError:
            return "[]"


def save_secret(profiles):
    """Save profiles to system keyring"""
    if sys.platform == "linux":
        try:
            subprocess.run([
                "secret-tool", "store",
                "--label=" + f"{APP_NAME} profiles",
                "service", APP_NAME,
                ], input=profiles.encode(), check=True,
            )
        except subprocess.CalledProcessError as e:
            logger.error(f"secret-tool error: {e}")

    elif sys.platform == "win32":
        try:
            win32cred.CredWrite({
                "Type": win32cred.CRED_TYPE_GENERIC,
                "TargetName": f"{APP_NAME} profiles",
                "CredentialBlob": profiles,
                "Persist": win32cred.CRED_PERSIST_LOCAL_MACHINE,
            }, 0)
        except pywintypes.error as e:
            sys.exit(e)


    elif sys.platform == "darwin":
        subprocess.run([
            "security", "add-generic-password",
            "-s", APP_NAME,
            "-a", "profiles",
            "-w", profiles,
            "-U",
            ], check=True,
        )


def remove_secret():
    """Remove profiles from system keyring"""
    if sys.platform == "linux":
        try:
            subprocess.run([
                "secret-tool", "clear",
                "service", APP_NAME,
                ], check=True,
            )
        except subprocess.CalledProcessError:
            pass

    elif sys.platform == "win32":
        try:
            win32cred.CredDelete(
                f"{APP_NAME} profiles",
                win32cred.CRED_TYPE_GENERIC,
                0,
            )
        except pywintypes.error:
            pass

    elif sys.platform == "darwin":
        subprocess.run([
            "security", "delete-generic-password",
            "-s", APP_NAME,
            ], check=True,
        )


def load_plain(profiles_path):
    """Load profiles from plaintext file"""
    path = os.path.expanduser(profiles_path)
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        logger.warning("Invalid profiles.json file")
        return []


def save_plain(profiles, profiles_path):
    """Save profiles to plaintext file"""
    path = os.path.expanduser(profiles_path)
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    if sys.platform == "linux":
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(profiles, f, indent=2)
    else:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(profiles, f, indent=2)


def remove_plain(profiles_path):
    """Remove profiles from plaintext file"""
    path = os.path.expanduser(profiles_path)
    if os.path.exists(path):
        os.remove(path)


def get_prompt_y(width, text, index_back):
    """Get prompt y position from length of text and terminal width"""
    lines = text.split("\n")
    used_lines = len(lines)
    for line in lines:
        used_lines += len(line) // width
    return max(used_lines - index_back, 0)


def pad_name(name, host, date, source, w):
    """Add spaces to name so string always fits max width"""
    host = host[:20]
    text = f" {name} {host:<{20}} {date:<{20}} {source:<{12}} "
    extra_spaces = w - len(text)
    if extra_spaces > 0:
        name = name + " " * extra_spaces
    return f" {name} {host:<{20}} {date:<{20}} {source:<{12}} "


def convert_time(unix_time):
    """Convert unix time to current time"""
    if unix_time:
        time_obj = datetime.fromtimestamp(unix_time)
        time_obj = time_obj.astimezone()
        return datetime.strftime(time_obj, "%Y.%m.%d %H:%M")
    return "Unknown"


def load_extensions(host):
    """Load early extensions and return auth from first matching check_host(host)"""
    if not host:
        return None
    path = os.path.expanduser(os.path.join(peripherals.config_path, "Extensions"))
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)
    extensions, invalid = utils.get_extensions(path)
    for ext_file, ext_name in extensions:
        if ext_file in invalid or ext_name in invalid:
            continue
        ext_dir = os.path.dirname(os.path.abspath(ext_file))
        if not os.path.exists(os.path.join(ext_dir, "early_load")):
            continue
        original_path = list(sys.path)
        sys.path.insert(0, ext_dir)
        try:
            spec = importlib.util.spec_from_file_location(ext_name, ext_file)
            if not spec or not spec.loader:
                logger.error(f"Early extension {ext_name}: cannot load spec")
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except Exception as e:
            logger.error(f"Early extension {ext_name} failed to load: {e}")
            continue
        check_host = getattr(module, "check_host", None)
        if not callable(check_host):
            continue
        try:
            auth = check_host(host)
            if auth:
                logger.info(f"Using extension {ext_name} authentication API")
                return auth
        except Exception as e:
            logger.error(f"Early extension {ext_name} check_host failed: {e}")
        finally:
            sys.path[:] = original_path
    return None


def init_auth(config, host=None):
    """Initialize discord authentication API class"""
    auth = None
    if config["extensions"] and ENABLE_EXTENSIONS:
        auth = load_extensions(host)
    if not auth:
        from endcord import auth
    from endcord import client_properties
    if config["client_properties"].lower() == "anonymous":
        client_prop = client_properties.get_anonymous_properties()
    else:
        client_prop = client_properties.get_default_properties()
    if config["custom_user_agent"]:
        client_prop = client_properties.add_user_agent(client_prop, config["custom_user_agent"])
    user_agent = client_prop["browser_user_agent"]
    client_prop = client_properties.encode_properties(client_prop)
    logger.debug(f"User-Agent: {user_agent}")
    return auth.Discord(host, client_prop, user_agent, proxy=config["proxy"]), auth


def main_tui(screen, profiles_enc, profiles_plain, selected, have_keyring, config):
    """Main profile manager tui"""
    global bordered, border_corners
    curses.use_default_colors()
    curses.curs_set(0)
    curses.mousemask(curses.ALL_MOUSE_EVENTS)
    curses.mouseinterval(0)
    curses.init_pair(2, -1, 241)

    bordered = not (config["compact"])
    border_corners = config["border_corners"]
    if config["color_default"] != [-1, -1]:
        curses.init_pair(1, config["color_default"][0], config["color_default"][1])
    else:
        curses.init_pair(1, -1, -1)
    if bordered:
        patch_texts(2)

    screen.bkgd(" ", curses.color_pair(1))
    screen.addstr(1, 0, MANAGER_TEXT, curses.color_pair(1))
    if not have_keyring:
        screen.addstr(3, 0, NO_KEYRING_TEXT, curses.color_pair(1))
    if bordered:
        draw_border(screen, 1)

    profiles = [
        {**p, "source": "keyring"} for p in profiles_enc
    ] + [
        {**p, "source": "plaintext"} for p in profiles_plain
    ]
    profiles = sorted(profiles, key=lambda x: x["name"])

    for num, profile in enumerate(profiles):
        if profile["name"] == selected:
            selected_num = num
            break
    else:
        selected_num = 0
    selected_button = 0

    run = True
    proceed = False
    x0 = int(bordered)
    button_spans = draw_buttons(screen, selected_button, screen.getmaxyx()[0] - int(bordered) - 1, screen.getmaxyx()[1])
    while run:
        regenerate = False
        h, w = screen.getmaxyx()
        w -= 2 * x0
        title_text = pad_name("Name", "Host", "Last used", "Save method", w)
        screen.addstr(4, x0, title_text, curses.color_pair(1) | curses.A_STANDOUT)

        for num, profile in enumerate(profiles):
            date = convert_time(profile["time"])
            host = profile.get("host") or HOST
            text = pad_name(profile["name"], host, date, profile["source"], w)
            if num == selected_num:
                screen.addstr(num + 5, x0, text, curses.color_pair(1) | curses.A_STANDOUT)
            else:
                screen.addstr(num + 5, x0, text, curses.color_pair(1))

        key = screen.getch()
        if key == curses.KEY_MOUSE or isinstance(key, tuple):   # translate mouse to keys
            if isinstance(key, tuple):   # from gtkcurses
                my, mx, key_type, pressed = key
            else:
                try:
                    _, mx, my, _, state = curses.getmouse()
                except curses.error:
                    continue
                pressed = True
                if state & curses.BUTTON4_PRESSED:
                    key_type = 64
                elif state & getattr(curses, "BUTTON5_PRESSED", 0):
                    key_type = 65
                elif state & (curses.BUTTON1_CLICKED | curses.BUTTON1_PRESSED):
                    key_type = 0
                else:
                    key_type = None
            key = None
            if pressed and key_type == 64:   # SCROLL UP
                key = curses.KEY_UP
            elif pressed and key_type == 65:   # SCROLL DOWN
                key = curses.KEY_DOWN
            elif pressed and key_type == 0:   # LEFT CLICK
                if 5 <= my < 5 + len(profiles):
                    if my - 5 == selected_num:   # click on selected profile loads it
                        selected_button = 0
                        key = 10
                    selected_num = my - 5
                elif my == h - 1:
                    for num, (start, end) in enumerate(button_spans):
                        if start <= mx < end:
                            selected_button = num
                            key = 10   # same as Enter on that button
        if key in (27, "ESC", "C-c"):
            break
        if key in (27, "ESC", "C-c"):
            break
        if key in (10, "ENTER"):
            if selected_button == 0 and profiles:   # LOAD
                proceed = True
                selected = profiles[selected_num]["name"]
                break
            elif selected_button == 1:   # ADD
                profile, add = manage_profile(screen, have_keyring, config)
                screen.clear()
                if add:
                    enc_source = profile.pop("source") == "keyring"
                    if enc_source:
                        for num, profile_s in enumerate(profiles_enc):
                            if profile_s["name"] == profile["name"]:
                                profiles_enc[num] = profile
                        else:
                            profiles_enc.append(profile)
                    else:
                        for num, profile_s in enumerate(profiles_plain):
                            if profile_s["name"] == profile["name"]:
                                profiles_plain[num] = profile
                        else:
                            profiles_plain.append(profile)
                regenerate = True
            elif selected_button == 2 and profiles:   # EDIT
                enc_source = profiles[selected_num]["source"] == "keyring"
                for num, profile in enumerate(profiles_enc if enc_source else profiles_plain):
                    if profile["name"] == profiles[selected_num]["name"]:
                        break
                profile, edit = manage_profile(screen, have_keyring, config, editing_profile=profiles[selected_num])
                screen.clear()
                if edit:
                    profile.pop("source")
                    if enc_source:
                        profiles_enc[num] = profile
                    else:
                        profiles_plain[num] = profile
                regenerate = True
            elif selected_button == 3 and profiles:   # DELETE
                profiles_enc, profiles_plain, deleted = delete_profile(screen, profiles_enc, profiles_plain, profiles[selected_num])
                screen.clear()
                if deleted and selected_num > 0:
                    selected_num -= 1
                regenerate = True
            elif selected_button == 4:   # QUIT
                break
        elif key in (curses.KEY_UP, "UP"):
            if selected_num > 0:
                selected_num -= 1
        elif key in (curses.KEY_DOWN, "DOWN"):
            if selected_num < len(profiles) - 1:
                selected_num += 1
        elif key in (curses.KEY_LEFT, "LEFT"):
            if selected_button > 0:
                selected_button -= 1
        elif key in (curses.KEY_RIGHT, "RIGHT"):
            if selected_button < 4:
                selected_button += 1
        elif key in (curses.KEY_RESIZE, "RESIZE"):
            screen.clear()
            regenerate = True

        if regenerate:
            screen.bkgd(" ", curses.color_pair(1))
            screen.addstr(1, 0, MANAGER_TEXT, curses.color_pair(1))
            if not have_keyring:
                screen.addstr(3, 0, NO_KEYRING_TEXT, curses.color_pair(1))
            profiles = [
                {**p, "source": "keyring"} for p in profiles_enc
            ] + [
                {**p, "source": "plaintext"} for p in profiles_plain
            ]
            profiles = sorted(profiles, key=lambda x: x["name"])

        if bordered:
            draw_border(screen, 1)
        button_spans = draw_buttons(screen, selected_button, h - int(bordered) - 1, w + 2*x0)
        screen.refresh()
    screen.clear()
    screen.refresh()

    return profiles_enc, profiles_plain, selected, proceed


def manage_profile(screen, have_keyring, config, editing_profile=None):
    """Wrapper around many steps for adding/editing profile"""
    profile = {
        "name": "",
        "time": None,
        "token": "",
        "source": "plaintext",
    }
    email = ""
    password = ""
    if editing_profile:
        profile = editing_profile

    step = 0
    step_history = []

    def set_step(new_step, mem=True):
        nonlocal step
        if mem and (not step_history or new_step != step_history[-1]):
            step_history.append(step)
        if not mem and step_history:
            step_history.pop(-1)
        step = new_step

    def prev_step():
        nonlocal step
        step = step_history.pop(-1)

    set_step(1)
    discord_auth = None
    run = True
    skip_login_prompt = False
    data = {}
    while run:
        if step == 1:   # profile name
            texts, proceed = text_prompt(screen, NAME_PROMPT_TEXT, ("PROFILE NAME: ", "HOST: "), init=(profile["name"], profile.get("host", HOST)), prompt_idx_back=5)
            if proceed:
                name, host = texts
                if not name:
                    name = "Default"
                profile["name"] = name
                if host and host != HOST:
                    profile["host"] = host
                else:
                    profile.pop("host", None)
                set_step(2)
            else:
                return profile, False

        elif step == 2:   # select login method
            # 100 - paste token, 200 - email and, 300 - qr code
            selection, proceed = select_prompt(screen, SELECT_LOGIN_TEXT, LOGIN_OPTIONS, -4)
            if proceed:
                set_step((selection + 1) * 100)
            else:
                prev_step()

        elif step == 100:   # token login
            token, proceed = text_prompt(screen, TOKEN_PROMPT_TEXT, ("TOKEN: ", ), mask=(True, ), init=(profile["token"], ), prompt_idx_back=3)
            if proceed:
                if token:
                    profile["token"] = token
                    set_step(900)
            else:
                prev_step()

        elif step == 200:   # email login
            if not discord_auth:
                discord_auth, _ = init_auth(config, profile.get("host", config["custom_host"]))
                if not discord_auth:
                    key_prompt(screen, FAILED_AUTH_INIT_TEXT)
                    set_step(2, mem=False)
                    continue
            proceed = True
            if not skip_login_prompt:
                texts, proceed = text_prompt(
                    screen,
                    EMAIL_LOGIN_TEXT,
                    ("EMAIL: ", "PASSWORD: "),
                    init=(email, password),
                    mask=(False, True),
                    prompt_idx_back=5,
                )
                email, password = texts
            if proceed:
                if email and password:
                    sms_code = ""
                    status, data = discord_auth.login(email, password)
                    if status == 0 and data:   # success
                        profile["token"] = data
                        return profile, True
                    if status == 1:   # mfa required
                        set_step(210)
                    elif status == 2:   # wrong password
                        key_prompt(screen, (UNABLE_LOGIN_TEXT, "Login or password is invalid", "", ANY_KEY_TEXT))
                    elif status == 3:   # verify phone number
                        trying = True
                        while trying:
                            sms_code = ""
                            sms_prompt = SMS_PROMPT_TEXT[:45] + email + SMS_PROMPT_TEXT[45:]
                            sms_code, proceed = text_prompt(screen, sms_prompt, ("SMS CODE: ", ), init=(sms_code, ), prompt_idx_back=3)
                            if not proceed:
                                break
                            if not sms_code:
                                continue
                            phone_status, phone_token = discord_auth.phone_verify(email, sms_code)
                            if phone_status == 1:
                                key_prompt(screen, ("Phone number is invalid or wrong." + CHECK_LOG, "", ANY_KEY_TEXT))
                                continue
                            elif phone_status == 2:
                                key_prompt(screen, NETWORK_ERROR_TEXT)
                                continue
                            success = discord_auth.authorize_ip(phone_token)
                            if success:
                                break
                            else:
                                key_prompt(screen, FAILED_AUTH_IP_TEXT)
                        skip_login_prompt = True
                    elif status == 4:   # verify email
                        trying = True
                        while trying:
                            email_url = ""
                            email_prompt = EMAIL_PROMPT_TEXT[:47] + email + EMAIL_PROMPT_TEXT[47:]
                            email_url, proceed = text_prompt(screen, email_prompt, ("URL: ", ), init=(email_url, ), prompt_idx_back=3)
                            if not proceed:
                                break
                            if not sms_code:
                                continue
                            match = re.search(r"token=([^&#]+)", email_url.strip())
                            if match:
                                email_token = match.group(1)
                            else:
                                key_prompt(screen, ("Provided url is invalid", "", ANY_KEY_TEXT))
                                continue
                            status = discord_auth.authorize_ip(email_token)
                            if status == 1:
                                key_prompt(screen, FAILED_AUTH_IP_TEXT)
                            elif status == 2:
                                key_prompt(screen, NETWORK_ERROR_TEXT)
                            else:
                                break
                        skip_login_prompt = True
                    elif status == 5:   # account suspended
                        key_prompt(screen, (UNABLE_LOGIN_TEXT, "Account is suspended.", "", ANY_KEY_TEXT))
                    elif status == 6:   # account disabled/marked for deletion
                        key_prompt(screen, (UNABLE_LOGIN_TEXT, "Account is disabled or marked for deletion.", "", ANY_KEY_TEXT))
                    elif status == 7:   # captcha required
                        key_prompt(screen, CAPTCHA_REQUIRED_TEXT)
                    elif status == 8:   # network error
                        key_prompt(screen, (UNABLE_LOGIN_TEXT, "Network error occurred, check log for more info.", "", ANY_KEY_TEXT))
            else:
                prev_step()

        elif step == 210:   # select mfa
            mfa_options = data.get("mfa_options", [])
            selection, proceed = select_prompt(screen, SELECT_MFA_TEXT, mfa_options, -3)
            if proceed:
                if mfa_options[selection] == "SMS":
                    set_step(211)
                elif mfa_options[selection] == "TOTP":
                    set_step(212)
            else:
                prev_step()

        elif step == 211:   # sms mfa
            proceed = key_prompt(screen, "Enter to send SMS with verification code, Esc to go back.", enter=True)
            if not proceed:
                set_step(210)
                continue
            status, phone_number = discord_auth.send_mfa_sms(data.get("ticket"))
            if status == 1:
                key_prompt(screen, ("Failed to authorize this ip address." + CHECK_LOG, "", ANY_KEY_TEXT))
                set_step(210)
                continue
            elif status == 2:
                key_prompt(screen, NETWORK_ERROR_TEXT)
                set_step(210)
                continue
            sms_prompt = SMS_PROMPT_TEXT[:45] + phone_number + SMS_PROMPT_TEXT[45:]
            sms_code = ""
            trying = True
            while trying:
                sms_code, proceed = text_prompt(screen, sms_prompt, ("SMS CODE: ", ), init=(sms_code, ), prompt_idx_back=3)
                if not proceed:
                    set_step(210)
                    break
                status, token = discord_auth.verify_mfa("sms", sms_code, data.get("login_instance_id"), data.get("ticket"))
                if status == 1:
                    key_prompt(screen, ("Failed to authorize this ip address." + CHECK_LOG, "", ANY_KEY_TEXT))
                    set_step(210)
                elif status == 2:
                    key_prompt(screen, NETWORK_ERROR_TEXT)
                    set_step(210)
                if token:
                    profile["token"] = token
                    set_step(900)
                    break

        elif step == 212:   # totp mfa
            totp_code = ""
            trying = True
            while trying:
                totp_code, proceed = text_prompt(screen, TOTP_PROMPT_TEXT, ("TOTP CODE: ", ), init=(totp_code, ), prompt_idx_back=3)
                if not proceed:
                    set_step(210)
                    break
                status, token = discord_auth.verify_mfa("totp", totp_code, data.get("login_instance_id"), data.get("ticket"))
                if token:
                    profile["token"] = token
                    set_step(900)
                    break

        elif step == 300:   # qr code login
            discord_auth, auth = init_auth(config, profile.get("host", config["custom_host"]))
            if not discord_auth:
                key_prompt(screen, FAILED_AUTH_INIT_TEXT)
                set_step(2, mem=False)
                continue
            from endcord import client_properties, qr_code
            if config["custom_user_agent"]:
                user_agent = config["custom_user_agent"]
            else:
                user_agent = client_properties.get_user_agent(anonymous=(config["client_properties"].lower() == "anonymous"))
            gateway_auth = auth.Gateway(user_agent, host=profile.get("host", config["custom_host"]), proxy=config["proxy"])
            success = gateway_auth.connect()
            if not success:
                key_prompt(screen, NETWORK_ERROR_TEXT)
                gateway_auth.disconnect_ws()
                set_step(2, mem=False)
                continue
            run = True
            drawing = False
            content_changed = True
            prev_timeout = True
            prev_state = None
            screen.nodelay(True)
            while run:
                key = screen.getch()
                if key == 27:  # ESC
                    set_step(2, mem=False)
                    break
                state = gateway_auth.get_state()
                timeout = gateway_auth.get_remaining_time()
                if int(timeout) != prev_timeout:
                    prev_timeout = timeout
                    content_changed = True
                timeout_text = f"Session will timeout in: {f"{(timeout) // 60}m {timeout % 60}s"}"
                if prev_state != state:
                    screen.clear()
                    screen.bkgd(" ", curses.color_pair(1))
                    prev_state = state
                if state != 1 and drawing:
                    drawing = False
                if state == 0:   # wait
                    pass
                elif state == 1:   # have fingerprint
                    fingerprint = gateway_auth.get_fingerprint()
                    url = f"https://{discord_auth.host}/ra/{fingerprint}"
                    if not drawing:
                        drawing = True
                elif state == 2 and content_changed:   # pending ticket
                    user_id, username = gateway_auth.get_user()
                    text = f"Waiting for verification. \nUsername:{username}\nUser ID: {user_id}\n " + timeout_text
                    draw_text(screen, text, center=True)
                    if bordered:
                        draw_border(screen, 1)
                    screen.refresh()
                elif state == 3:   # success
                    ticket = gateway_auth.get_ticket()
                    status, encrypted_token = discord_auth.exchange_ticket(ticket)
                    if status == 1:
                        screen.nodelay(False)
                        key_prompt(screen, ("Failed to exchange ticket." + CHECK_LOG, "", ANY_KEY_TEXT))
                        set_step(2, mem=False)
                        break
                    elif status == 2:
                        screen.nodelay(False)
                        key_prompt(screen, CAPTCHA_REQUIRED_TEXT)
                        set_step(2, mem=False)
                        break
                    elif status == 3:
                        screen.nodelay(False)
                        key_prompt(screen, NETWORK_ERROR_TEXT)
                        set_step(2, mem=False)
                        break
                    token = gateway_auth.decrypt_token(encrypted_token)
                    profile["token"] = token
                    gateway_auth.disconnect_ws()
                    set_step(900, mem=False)
                    break
                elif state in (4, 5, 6):   # network error, timeout, cancel
                    if state == 4:
                        text = NETWORK_ERROR_TEXT
                    elif state == 5:
                        text = ("Authentication session timed out. Try again.", "", ANY_KEY_TEXT)
                    elif state == 6:
                        text = ("Authentication session has been canceled. Try again.", "", ANY_KEY_TEXT)
                    else:
                        text = "unknown"
                    screen.nodelay(False)
                    key_prompt(screen, text)
                    gateway_auth.disconnect_ws()
                    set_step(2, mem=False)
                    break
                if drawing and content_changed:
                    content_changed = False
                    text_above = "Scan this QR code with your phone to login:"
                    text_below = url + "\n\n" + timeout_text + "\nEsc to go back."
                    qr_code.draw_qr_curses(screen, url, text_above, text_below, color_id=0, margin=bordered)
                    if bordered:
                        draw_border(screen, 1)
                    screen.refresh()
                time.sleep(0.1)
            screen.nodelay(False)

        elif step == 900:   # save method
            if not have_keyring or editing_profile:   # skip asking for source
                return profile, True
            source, proceed = select_prompt(screen, SOURCE_PROMPT_TEXT, SOURCE_PROMPT_OPTIONS, -3)
            if source:
                profile["source"] = "plaintext"
            else:
                profile["source"] = "keyring"
            if proceed:
                return profile, True
            prev_step()


def delete_profile(screen, profiles_enc, profiles_plain, selected_profile):
    """Yes/No window asking to delete specified profile"""
    screen.clear()
    selected_name = selected_profile["name"]
    enc_source = selected_profile["source"] == "keyring"
    for num, profile in enumerate(profiles_enc if enc_source else profiles_plain):
        if profile["name"] == selected_name:
            break

    run = True
    while run:
        h, w = screen.getmaxyx()
        text = f"Are you sure you want to delete {profile["name"]} profile? Enter/Y / Esc/N"
        text = text.center(w)
        screen.addstr(int(h/2), 0, text, curses.color_pair(1) | curses.A_BOLD)
        if bordered:
            draw_border(screen, 1)

        key = screen.getch()
        if key in (27, 110, "ESC", "n"):
            return profiles_enc, profiles_plain, False
        if key in (10, 121, "ENTER", "y"):
            if enc_source:
                profiles_enc.pop(num)
            else:
                profiles_plain.pop(num)
            return profiles_enc, profiles_plain, True


def text_prompt(screen, description_text, prompts, init=None, mask=None, prompt_idx_back=0, spacing=1):
    """Prompt to type/paste multiple text lines"""

    if init is None:
        init = [""] * len(prompts)
    if mask is None:
        mask = [False] * len(prompts)

    texts = list(init)
    selected = 0

    screen.clear()
    screen.bkgd(" ", curses.color_pair(1))
    description_text = "\n".join((" " * 2) + line.lstrip(" ") for line in description_text.split("\n"))
    screen.addstr(1, 0, description_text, curses.color_pair(1))
    if bordered:
        draw_border(screen, 1)

    _, w = screen.getmaxyx()
    if bordered:
        w -= 3
    base_y = get_prompt_y(w, description_text, prompt_idx_back)
    input_index = len(texts[selected])

    def draw():
        for i, prompt in enumerate(prompts):
            y = base_y + i * (1 + spacing)
            prompt_len = len(prompt) + 2
            text = texts[i]
            if mask[i]:
                shift = max(len(text) - (w - prompt_len), 0)
                line = prompt + "•" * len(text[-(w-prompt_len):])
                screen_input_index = input_index - shift
            else:
                shift = max(len(text) - (w - prompt_len), 0)
                line = prompt + text[-(w-prompt_len):]
                screen_input_index = input_index - shift
            line += " " * (w - len(line) - 1)
            if i == selected:
                screen.addstr(y, 1 + bordered, line, curses.color_pair(1) | curses.A_STANDOUT)
                if screen_input_index + prompt_len - 1 < w:
                    screen.addch(y, screen_input_index + prompt_len - 1 + bordered, line[screen_input_index + prompt_len - 2], curses.color_pair(2))
            else:
                screen.addstr(y, 1 + bordered, line, curses.color_pair(2))    # gray
        if bordered:
            draw_border(screen, 1)
        screen.refresh()

    draw()

    run = True
    proceed = False
    while run:
        key = screen.getch()

        if key == 27:  # ESC
            screen.nodelay(True)
            key = screen.getch()
            if key == -1:
                screen.nodelay(False)
                break
            sequence = [27, key]
            while key != -1:
                key = screen.getch()
                sequence.append(key)
                if key == 126:
                    break
                if key == 27:
                    sequence.append(-1)
                    break
            screen.nodelay(False)
            if sequence[-1] == -1 and sequence[-2] == 27:
                break
        elif key == "ESC":
            break

        elif isinstance(key, str) and key.startswith("PASTE_TEXT"):
            pasted = key[11:].replace("\n", " ")
            texts[selected] = texts[selected][:input_index] + pasted + texts[selected][input_index:]
            input_index += len(pasted)
        elif key in ("C-v", "C-S-v") and uses_gtkcurses:
            res = curses.paste_clipboard()
            if isinstance(res, str):
                pasted = res.replace("\n", " ")
                texts[selected] = texts[selected][:input_index] + pasted + texts[selected][input_index:]
                input_index += len(pasted)

        elif key in (10, "ENTER"):
            try:
                selected = next(i for i, t in enumerate(texts) if not t.strip())
            except StopIteration:
                proceed = True
                break

        elif key in (BACKSPACE, 127, "BACKSPACE") and input_index > 0:
            texts[selected] = texts[selected][:input_index-1] + texts[selected][input_index:]
            input_index -= 1

        if key in (curses.KEY_UP, "UP"):
            selected = max(0, selected - 1)
            input_index = len(texts[selected])
        elif key in (curses.KEY_DOWN, "DOWN"):
            selected = min(len(prompts) - 1, selected + 1)
            input_index = len(texts[selected])
        elif key in (curses.KEY_LEFT, "LEFT") and input_index > 0:
            input_index -= 1
        elif key in (curses.KEY_RIGHT, "RIGHT") and input_index < len(texts[selected]):
            input_index += 1

        elif isinstance(key, int) and 32 <= key <= 126:
            texts[selected] = texts[selected][:input_index] + chr(key) + texts[selected][input_index:]
            input_index += 1
        elif isinstance(key, str) and len(key) == 1:
            texts[selected] = texts[selected][:input_index] + key + texts[selected][input_index:]
            input_index += 1

        elif key in (9, "TAB"):
            selected = (selected + 1) % len(prompts)
            input_index = len(texts[selected])

        draw()

    screen.clear()
    screen.refresh()

    texts = [t.strip() for t in texts]
    if len(texts) == 1:
        texts = texts[0]
    return texts, proceed


def select_prompt(screen, description_text, options, y_offset):
    """Prompt to select from given options"""
    screen.clear()
    screen.bkgd(" ", curses.color_pair(1))
    h, w = screen.getmaxyx()
    if bordered:
        w -= 2
    for num, line in enumerate(description_text):
        screen.addstr(num+1, 0, line.center(w), curses.color_pair(1))
    run = True
    proceed = False
    selected_num = 0
    longest = len(max(options, key=len)) + 2
    while run:
        y = len(description_text) + y_offset
        h, w = screen.getmaxyx()
        if bordered:
            draw_border(screen, 1)
            w -= 2
        for num, option in enumerate(options):
            text = option.center(longest)
            x_gap = (w - longest) // 2
            if num == selected_num:
                screen.addstr(y, x_gap, text, curses.color_pair(1) | curses.A_STANDOUT)
            else:
                screen.addstr(y, x_gap, text, curses.color_pair(1))
            y += 1

        key = screen.getch()

        if key in (27, "ESC"):
            break

        elif key in (10, "ENTER"):
            proceed = True
            break

        elif key in (curses.KEY_UP, "UP"):
            if selected_num > 0:
                selected_num -= 1

        elif key in (curses.KEY_DOWN, "DOWN"):
            if selected_num < len(options) - 1:
                selected_num += 1

        _, w = screen.getmaxyx()
        if bordered:
            draw_border(screen, 1)
            w -= 2
        screen.refresh()

    screen.clear()
    screen.refresh()

    return selected_num, proceed


def key_prompt(screen, description_text, enter=False):
    """Prompt to press enter/esc or any key"""
    screen.clear()
    screen.bkgd(" ", curses.color_pair(1))
    _, w = screen.getmaxyx()
    for num, line in enumerate(description_text):
        screen.addstr(num+1, 0, line.center(w), curses.color_pair(1))
    if bordered:
        draw_border(screen, 1)
    run = True
    proceed = False
    while run:
        key = screen.getch()
        if key not in (-1, "RESIZE", "FOCUS_IN", "FOCUS_OUT") and not isinstance(key, tuple) and not enter:
            proceed = True
            break
        if key in (27, 110, "ESC", "n"):
            break
        elif key in (10, 121, "ENTER", "y"):
            proceed = True
            break
    screen.clear()
    screen.refresh()
    return proceed


def draw_text(screen, text, center=False):
    """Draw text on screen, optionally centered"""
    _, w = screen.getmaxyx()
    for num, line in enumerate(text.split("\n")):
        if center:
            screen.insstr(num+1, 0, line.center(w), curses.color_pair(1))
        else:
            text = "\n".join((" " * 2) + line.lstrip(" ") for line in text.split("\n"))
            screen.insstr(num+1, 0, line, curses.color_pair(1))


def draw_buttons(screen, selected, y, w):
    """Draw buttons and return list of their x spans"""
    # build button strings
    buttons = []
    for button in ("Load", "Add", "Edit", "Delete", "Quit"):
        buttons.append(f"[{button.center(8)}]")

    raw_str = "  ".join(buttons)
    total_len = len(raw_str)
    start_x = max((w - total_len) // 2, 0)

    # draw buttons
    x = start_x
    spans = []
    for num, button in enumerate(buttons):
        attr = curses.color_pair(1) | (curses.A_STANDOUT if num == selected else 0)
        screen.addstr(y, x, button, attr)
        spans.append((x, x + len(button)))
        x += len(button) + 2
    return spans


def draw_border(screen, color):
    """Draw border at screen borders with custom corners"""
    h, w = screen.getmaxyx()
    try:
        screen.hline(0, 1, curses.ACS_HLINE, w - 2, curses.color_pair(color))
        screen.hline(h - 1, 1, curses.ACS_HLINE, w - 2, curses.color_pair(color))
        screen.vline(1, 0, curses.ACS_VLINE, h - 2, curses.color_pair(color))
        screen.vline(1, w - 1, curses.ACS_VLINE, h - 2, curses.color_pair(color))
        screen.addstr(0, 0, border_corners[0], curses.color_pair(color))
        screen.addstr(0, w - 1, border_corners[2], curses.color_pair(color))
        screen.addstr(h - 1, 0, border_corners[1], curses.color_pair(color))
        screen.addstr(h - 1, w - 1, border_corners[3], curses.color_pair(color))
    except curses.error:   # errors randomly when resizing
        pass


def update_time(profiles_enc, profiles_plain, profile_name):
    """Update time for selected profile"""
    for profile in profiles_enc:
        if profile["name"] == profile_name:
            profile["time"] = int(time.time())
            return
    for profile in profiles_plain:
        if profile["name"] == profile_name:
            profile["time"] = int(time.time())
            return


def update_host(profiles_enc, profiles_plain, selected, config, force_host):
    """Set runtime host for selected profile: force_host > profile host > config custom_host"""
    for profile in profiles_enc + profiles_plain:
        if profile["name"] == selected:
            host = force_host or profile.get("host") or config["custom_host"]
            if host:
                profile["host"] = host


def manage(profiles_path, external_selected, config, force_host=None, force_open=False):
    """Manage and return profiles and selected profile"""
    have_keyring = True
    if sys.platform == "linux" and not shutil.which("secret-tool"):
        have_keyring = False
        logger.warning("Cant use keyring: 'libsecret' package is not installed")

    selected = None
    if have_keyring:
        profiles_enc = load_secret()
        try:
            profiles_enc = json.loads(profiles_enc)
        except json.JSONDecodeError:
            remove_secret()   # failsafe for remnants of old save method
            profiles_enc = None
        if not profiles_enc:
            profiles_enc = []
        else:
            selected = profiles_enc["selected"]
            profiles_enc = profiles_enc["profiles"]
    else:
        profiles_enc = []
    profiles_plain = load_plain(profiles_path)
    if profiles_plain:
        if not selected:
            selected = profiles_plain["selected"]
        profiles_plain = profiles_plain["profiles"]

    if external_selected:
        selected = external_selected

    if (bool(profiles_enc) or bool(profiles_plain)) and selected is not None and not force_open:
        update_time(profiles_enc, profiles_plain, selected)
        if have_keyring:
            save_secret(json.dumps({"selected": selected, "profiles": profiles_enc}))
        save_plain({"selected": selected, "profiles": profiles_plain}, profiles_path)
        update_host(profiles_enc, profiles_plain, selected, config, force_host)
        profiles = {
            "selected": selected,
            "keyring": profiles_enc,
            "plaintext": profiles_plain,
        }
        return profiles, selected, True


    # if no profiles and have working keyring
    if sys.platform == "linux" and not (bool(profiles_enc) or bool(profiles_plain)) and have_keyring:
        have_keyring = setup_secret_service()

    try:
        data = curses.wrapper(main_tui, profiles_enc, profiles_plain, selected, have_keyring, config)
        if not data:
            sys.exit(0)
        else:
            profiles_enc, profiles_plain, selected, proceed = data
    except curses.error as e:
        if str(e) == "addwstr() returned ERR":
            sys.exit("There was no enough space to render the TUI, please increase the terminal size")
        if str(e) != "endwin() returned ERR":
            import traceback
            logger.error("".join(traceback.format_exception(e)))
            sys.exit("Curses error, see log for more info")
        proceed = False

    if (bool(profiles_enc) or bool(profiles_plain)):
        if proceed:
            update_time(profiles_enc, profiles_plain, selected)
        if have_keyring:
            save_secret(json.dumps({"selected": selected, "profiles": profiles_enc}))
        save_plain({"selected": selected, "profiles": profiles_plain}, profiles_path)
        update_host(profiles_enc, profiles_plain, selected, config, force_host)
        profiles = {
            "selected": selected,
            "keyring": profiles_enc,
            "plaintext": profiles_plain,
        }
        return profiles, selected, proceed
    if have_keyring:
        save_secret(json.dumps({"selected": selected, "profiles": profiles_enc}))
    save_plain({"selected": selected, "profiles": profiles_plain}, profiles_path)
    return None, None, False


def refresh_token(new_token, profile_name, profiles_path):
    """Refresh token for specified profile in keyring and plaintext"""
    try:
        profiles_enc = load_secret()
        profiles_enc = json.loads(profiles_enc)
        if profiles_enc:
            profiles_enc = profiles_enc["profiles"]
        else:
            profiles_enc = []
    except Exception:
        profiles_enc = []

    profiles_plain = load_plain(profiles_path)
    if profiles_plain:
        profiles_plain = profiles_plain["profiles"]

    for profile in profiles_enc:
        if profile["name"] == profile_name:
            profile["token"] = new_token
            logger.info(f"Token refreshed for profile {profile_name}")
            break
    else:
        for profile in profiles_plain:
            if profile["name"] == profile_name:
                profile["token"] = new_token
                logger.info(f"Token refreshed for profile {profile_name}")
                break
        else:
            logger.info(f"Failed refreshing token for profile {profile_name}")
            return False

    if profiles_enc:
        save_secret(json.dumps({"selected": profile_name, "profiles": profiles_enc}))
    if profiles_plain:
        save_plain({"selected": profile_name, "profiles": profiles_plain}, profiles_path)

    return True
