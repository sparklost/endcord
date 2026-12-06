# endcord - Copyright (C) 2025-2026 SparkLost. All Rights Reserved.
# Source-available under the Endcord License. See LICENSE for terms.
# Redistribution of modified versions is not permitted.

import logging
import re
import time
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)
DISCORD_EPOCH_MS = 1420070400000
STATUS_STRINGS = ("online", "idle", "dnd", "invisible")
TIME_FORMATS = ("%Y-%m-%d", "%Y-%m-%d-%H-%M", "%H:%M:%S", "%H:%M")
TIME_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}
NOTIFICATION_VALUES = ("all", "mentions", "nothing", "default", "suppress_everyone", "suppress_roles")
PAST_WORDS = {"ago", "earlier", "before", "last"}
FUTURE_WORDS = {"in", "later", "after", "next"}
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]

match_from = re.compile(r"from:<@\d*>")
match_mentions = re.compile(r"mentions:<@\d*>")
match_has = re.compile(r"has:(?:link|embed|file|video|image|sound|sticker)")
match_before = re.compile(r"before:\d{4}-\d{2}-\d{2}")
match_after = re.compile(r"after:\d{4}-\d{2}-\d{2}")
match_in = re.compile(r"in:<#\d*>")
match_pinned = re.compile(r"pinned:(?:true|false)")
match_time = re.compile(r"\b([1-9])\s?(am|pm)\b")   # 1 pm, 1am
match_time_zero = re.compile(r"\b(0[1-9]|1\d|2[0-4])(?:\s?(am|pm))?\b")   # 00, 01, 11, 24, 01pm, 11pm, 21pm, 01 am
match_time_clock = re.compile(r"\b([01]\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?(?:\s?(am|pm))?\b")   # 22:59, 03:33 AM, 03:33pm, 11:11:11 am
match_duration = re.compile(r"(\d+(?:\.\d+)?)\s*(s|sec|second|m|min|minute|h|hr|hour|d|day|w|week|mo|mon|month|y|yr|year)\b")

match_setting = re.compile(r"(\w+) ?= ?(.+)")
match_channel = re.compile(r"<#(\d*)>")
match_profile = re.compile(r"<@(\d*)>")

match_command_arguments = re.compile(r"--(\S+)=(\w+|\"[^\"]+\")?")

match_string_select = re.compile(r"string_select(?: (\d+))?\s+(.+)")
match_time_with_unit = re.compile(r"(\d+)([wdhms])")


def date_to_snowflake(date, end=False):
    """Convert date to discord snowflake, rounded to day start, if end=True then is rounded to day end"""
    try:
        time_obj = datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        time_obj = datetime.now()
        time_obj = time_obj.replace(hour=0, minute=0, second=0, microsecond=0)
    # timestamp cant be larger than now
    if int(time_obj.timestamp()) > time.time():
        time_obj = datetime.now()
        time_obj = time_obj.replace(hour=0, minute=0, second=0, microsecond=0)
        time_obj = time_obj.replace(tzinfo=timezone.utc)
    if end:
        time_obj += timedelta(days=1)
    return (int(time_obj.timestamp()) * 1000 - DISCORD_EPOCH_MS) << 22


def date_to_timestamp(date):
    """Convert date to discord snowflake, rounded to day start, if end=True then is rounded to day end"""
    time_obj = None
    # try various time formats
    for time_format in TIME_FORMATS:
        try:
            time_obj = datetime.strptime(date, time_format)
        except ValueError:
            continue

    if not time_obj:
        time_obj = datetime.now()
        time_obj = time_obj.replace(hour=0, minute=0, second=0, microsecond=0)

    # set current date if its unset
    if time_obj.year == 1900:
        now = datetime.now()
        time_obj = time_obj.replace(year=now.year, month=now.month, day=now.day)

    return int(time_obj.timestamp())


def time_string_seconds(time_str):
    """Convert time string to seconds.Strings: 1w, 2d, 3h, 4m, 5s"""
    try:
        return int(time_str)
    except ValueError:
        pass
    total = 0
    for value, unit in re.findall(match_time_with_unit, time_str.lower()):
        total += int(value) * TIME_UNITS[unit]
    if not total:
        return 0
    return total


def rel_months_to_seconds(n, from_dt, direction):
    """Convert N months (can be float) to seconds relative to given datetime object in given direction"""
    whole = int(n)
    remainder = n - whole
    num_months = whole + (1 if remainder else 0)
    total_seconds = 0.0
    for i in range(num_months):
        month_offset = from_dt.month + i * direction
        year = from_dt.year + (month_offset - 1) // 12
        month = (month_offset - 1) % 12 + 1
        days = (datetime(year + (month == 12), month % 12 + 1, 1) - datetime(year, month, 1)).days
        total_seconds += days * (remainder if (i == whole) else 1.0) * 86400
    return total_seconds


def parse_time(text):
    """
    Smart time parser. Convert strings to timestamp:
    5pm; 13; 3pm tomorrow; 2d ago; 1h 30m; 2 weeks later; 3pm 2d ago; tomorrow 4pm;
    after 2hr 15min; in 3d; 23:42:42 AM; 5m ago; in 1.5mo; 5 min ago; 05 in 3 days;
    3 days ago 22; after 5 days 03:33 AM; 10th july; may 22 10 pm; 11.12.2026 13:37
    """
    text = text.strip().lower()
    text = " ".join((w.rstrip("s") for w in text.split(" ")))   # remove S from the end of all words
    words_list = text.split(" ")
    words = set(words_list)
    target = datetime.now().astimezone()

    if not text:
        return int(target.timestamp())

    # exact matches
    if text == "today":
        return int(target.timestamp())
    if text == "tomorrow":
        return int((target + timedelta(days=1)).timestamp())
    if text == "yesterday":
        return int((target - timedelta(days=1)).timestamp())

    # direction
    if words & FUTURE_WORDS:
        sign = 1
    elif words & PAST_WORDS:
        sign = -1
    else:
        sign = 1

    # relative day keywords
    if "tomorrow" in words:
        target += timedelta(days=1)
    if "yesterday" in words:
        target -= timedelta(days=1)

    # month month dates
    month = None
    for i, word in enumerate(words):
        if word in MONTHS:
            month = MONTHS.index(word) + 1
            break
    if month:
        full = word
        day = 1
        try:
            day = int(words_list[max(i-1, 0)].rstrip("th"))
            full = f"{word} {day}"
        except (ValueError, IndexError):
            day = int(words_list[max(i+1, 0)].rstrip("th"))
            full = f"{word} {day}"
        target = target.replace(month=month, day=day, hour=12, minute=0, second=0)
        text = text.replace(full, "")   # consume match

    # match dates
    for word in words:
        if word.count(".") == 2:
            day, month, year = word.split(".")
            try:
                target = target.replace(year=int(year), month=int(month), day=int(day), hour=12, minute=0, second=0)
                text = text.replace(word, "")   # consume match
            except ValueError:
                pass
            break

    # duration combinations only around future/past words - consume that string
    total = 0.0
    for match in re.finditer(match_duration, text):
        value, unit = match.groups()
        full = match.group()
        if unit.startswith("s"):
            total += float(value)   # seconds
        elif unit.startswith("mi") or unit == "m":
            total += float(value) * 60   # minutes
        elif unit.startswith("h"):
            total += float(value) * 3600   # hours
        elif unit.startswith("d"):
            total += float(value) * 86400   # days
        elif unit.startswith("w"):
            total += float(value) * 604800   # weeks
        elif unit.startswith("mo"):
            total += rel_months_to_seconds(float(value), target, sign)   # months (30 days)
        elif unit.startswith("y"):
            total += float(value) * 31536000   # years (365 days)
        text = text.replace(full + "s", "").replace(full, "")   # consume match
    if total:
        target += timedelta(seconds=(total * sign))

    # from the rest: parse clock time and replace in built time obj
    match = re.search(match_time, text)
    minute = None
    second = None
    am_pm_group = 2
    if not match:
        match = re.search(match_time_clock, text)
        if match:
            minute = match.group(2)
            second = match.group(3)
            am_pm_group = 4
    if not match:
        match = re.search(match_time_zero, text)
    if match:
        text = text.replace(match.group(), "")   # consume match
        hour = int(match.group(1))
        am_pm = match.group(am_pm_group)
        if set(text.split(" ")) - (FUTURE_WORDS | PAST_WORDS):
            if am_pm:
                if hour >= 24:
                    return None
                if am_pm == "pm" and hour != 12:
                    hour += 12
                if am_pm == "am" and hour == 12:
                    hour = 0
            target = target.replace(
                hour=hour,
                minute=(int(minute) if minute else 0),
                second=(int(second) if second else 0),
            )

    return int(target.timestamp())


def read_value(text, idx):
    """Read quoted and unquoted value from string index"""
    length = len(text)
    # quoted value
    if idx < length and text[idx] == '"':
        idx += 1
        start = idx
        while idx < length and text[idx] != '"':
            idx += 1
        value = text[start:idx]
        return value, idx + 1

    # unquoted value
    start = idx
    while idx < length and text[idx] != " ":
        idx += 1
    return text[start:idx], idx



def search_string(text):
    """
    Parse search string.
    from:[<@ID>]
    mentions:[<@ID>]
    has:[link|embed|file|video|image|sound|sticker]
    before:[2015-01-01]
    after:[2015-01-01]
    in:[<#ID>]
    pinned:[true|false]
    """
    author_id = []
    for match in re.findall(match_from, text):
        text = text.replace(match, "")
        author_id.append(match[7:-1])
    mentions = []
    for match in re.findall(match_mentions, text):
        text = text.replace(match, "")
        author_id.append(match[11:-1])
    has = []
    for match in re.findall(match_has, text):
        text = text.replace(match, "")
        has.append(match[4:])
    max_id = []
    for match in re.findall(match_before, text):
        text = text.replace(match, "")
        max_id.append(date_to_snowflake(match[7:]))
    min_id = []
    for match in re.findall(match_after, text):
        text = text.replace(match, "")
        min_id.append(date_to_snowflake(match[6:], end=True))
    channel_id = []
    for match in re.findall(match_in, text):
        text = text.replace(match, "")
        channel_id.append(match[5:-1])
    pinned = []
    for match in re.findall(match_pinned, text):
        text = text.replace(match, "")
        pinned.append(match[7:])
    text = text.strip()
    return text, channel_id, author_id, mentions, has, max_id, min_id, pinned


def check_start_command(text, my_commands, guild_commands, permitted_guild_commands):
    """Check if string is valid start of command"""
    app_name = text.split(" ")[0][1:].lower()
    if not app_name:
        return False
    for command in my_commands:
        if command["app_name"].lower().replace(" ", "_") == app_name:
            return True
    for num, command in enumerate(guild_commands):
        if permitted_guild_commands[num] and command["app_name"].lower().replace(" ", "_") == app_name:
            return True
    return False


def verify_option_type(option_value, option_type, roles, channels):
    """Check if option value is of correct type"""
    if option_type in (1, 2):   # SUB_COMMAND and SUB_COMMAND_GROUP
        if not option_value:
            return False   # skip subcommands
    if option_type == 3:   # STRING
        return not (
            bool(re.search(match_profile, option_value)) or
            bool(re.search(match_channel, option_value))
        )
    if option_type == 4:   # INTEGER
        try:
            int(option_value)
            return True
        except ValueError:
            pass
    elif option_type == 5:   # BOOLEAN
        try:
            bool(option_value)
            return True
        except ValueError:
            pass
    elif option_type == 6:   # USER
        return bool(re.search(match_profile, option_value))
    elif option_type == 7:   # CHANNEL
        match = re.search(match_channel, option_value)
        if match:
            channel_id = match.group(1)
            for channel in channels:
                if channel["id"] == channel_id:
                    return True
    elif option_type == 8:   # ROLE
        match = re.search(match_profile, option_value)
        if match:
            role_id = match.group(1)
            for role in roles:
                if role["id"] == role_id:
                    return True
    elif option_type == 9:   # MENTIONABLE
        return bool(re.search(match_profile, option_value))
    elif option_type == 10:   # NUMBER
        try:
            float(option_value)
            return True
        except ValueError:
            pass
    elif option_type == 11:   # ATTACHMENT
        if option_value == 0:
            return True
    return False


def app_command_string(text, my_commands, guild_commands, permitted_guild_commands, roles, channels, dm, autocomplete):
    """Parse app command string and prepare data payload"""
    app_name = text.split(" ")[0][1:].lower()
    if not app_name:
        return None, None, None

    #  verify command
    command_name = text.split(" ")[1]
    if command_name.startswith("--"):
        return None, None, None
    for num, command in enumerate(guild_commands):
        if permitted_guild_commands[num] and command["name"] == command_name and command["app_name"].lower().replace(" ", "_") == app_name:
            app_id = command["app_id"]
            break
    else:
        for command in my_commands:
            if command["name"] == command_name and command["app_name"].lower().replace(" ", "_") == app_name:
                if dm and not command.get("dm"):
                    return None, None, None   # command not allowed in dm
                app_id = command["app_id"]
                break
        else:
            return None, None, None

    # get subcommands
    try:
        subcommand_group_name = text.split(" ")[2]
        if subcommand_group_name.startswith("--"):
            subcommand_group_name = None
    except IndexError:
        subcommand_group_name = None
    if subcommand_group_name:
        try:
            subcommand_name = text.split(" ")[3]
            if subcommand_name.startswith("--"):
                subcommand_name = None
        except IndexError:
            subcommand_name = None
    else:
        subcommand_name = None

    command_options = []
    for match in re.finditer(match_command_arguments, text):
        if len(match.groups()) == 2:
            value = match.group(2)
        else:
            value = 0
        command_options.append((match.group(1), value))   # (name, value)
    context_options = command.get("options", [])

    # verify subcommands and groups
    subcommand = None
    subcommand_group = None
    if subcommand_group_name:
        for subcmd in context_options:
            if subcmd["type"] == 1 and subcmd["name"] == subcommand_group_name:   # subcommand
                subcommand = subcmd
                context_options = subcmd.get("options", [])
                break
            elif subcmd["type"] == 2 and subcmd["name"] == subcommand_group_name:   # group
                subcommand_group = subcmd
                break
    if subcommand_group and subcommand_name:   # subcommand after group
        for subcmd in subcommand_group.get("options", []):
            if subcmd["type"] == 1 and subcmd["name"] == subcommand_name:
                subcommand = subcmd
                context_options = subcmd.get("options", [])
                break

    # add and verify options
    need_attachment = False
    options = []
    required = True
    for num, (option_name, option_value) in enumerate(command_options):
        for option in context_options:
            if option["name"] == option_name:
                break
        option_value_clean = option_value
        if option["type"] == 11:
            need_attachment = True
            option_value_clean = 0
        if not autocomplete and not (option_value_clean and verify_option_type(option_value_clean, option["type"], roles, channels)):
            return None, None, None
        option_dict = {
            "type": option["type"],
            "name": option["name"],
            "value": option_value_clean,
        }
        if autocomplete and num == len(command_options) - 1:   # if its last option
            option_dict["focused"] = True   # what "focused" means ?
        options.append(option_dict)

    # check for required
    for option in context_options:
        if option.get("required"):
            for option_name, _ in command_options:
                if option["name"] == option_name:
                    break
            else:
                return None, None, None   # missing required option

    # dont allow command with options but none is set
    if not options and not subcommand_group_name and context_options and required:
        return None, None, None

    # add subcommands and groups
    if subcommand:
        options = [{
            "type": subcommand["type"],
            "name": subcommand["name"],
            "options": options,
        }]
        if not options[0]["options"]:
            options[0].pop("options")
    if subcommand_group:
        options = [{
            "type": subcommand_group["type"],
            "name": subcommand_group["name"],
            "options": options,
        }]
        if not options[0]["options"]:
            options[0].pop("options")
            return None, None, None   # cant have group without subcommand

    command_data = {
        "version": command["version"],
        "id": command["id"],
        "name": command["name"],
        "type": 1,   # only slash commands
        "options": options,
        "attachments": [],
    }
    return command_data, app_id, need_attachment


def split_command_binding(text):
    """Split string into multiple strings on ";" and ignore whitespace and newline"""
    # Using null character as placeholder
    parts = text.replace("\\;", "\x00").split(";")
    return [p.replace("\x00", ";").strip() for p in parts]


def command_string(text):
    """Parse command string"""

    # 0 - UNKNOWN
    cmd_type = 0
    cmd_args = {}
    text_lower = text.lower()
    forum = True
    close = True   # set to 2 to disable close only on command-binding

    # 1 - SET
    if text_lower.startswith("set "):
        # "set [key] = [value]" / "set [key]=[value]"
        cmd_type = 1
        match = re.search(match_setting, text)
        if match:
            key = match.group(1)
            value = match.group(2)
            if not (key and value):
                cmd_type = 0
        else:
            cmd_type = 0
        cmd_args = {
            "key": key,
            "value": value,
        }

    # 2 - BOTTOM
    elif text_lower.startswith("bottom"):
        cmd_type = 2

    # 3 - GOTO_REPLY
    elif text_lower.startswith("goto_reply"):
        cmd_type = 3
        forum = False

    # 4 - DOWNLOAD
    elif text_lower.startswith("download"):
        cmd_type = 4
        forum = False
        try:
            num = max(int(text.split(" ")[1]) - 1, 0)
            cmd_args = {"num": num}
        except (IndexError, ValueError):
            pass

    # 5 - OPEN_LINK
    elif text_lower.startswith("open_link"):
        cmd_type = 5
        forum = False
        try:
            num = max(int(text.split(" ")[1]) - 1, 0)
            cmd_args = {"num": num}
        except (IndexError, ValueError):
            pass

    # 6 - PLAY
    elif text_lower.startswith("play") and text_lower[4:5] != "_":
        cmd_type = 6
        forum = False
        try:
            num = max(int(text.split(" ")[1]) - 1, 0)
            cmd_args = {"num": num}
        except (IndexError, ValueError):
            pass

    # 7 - CANCEL
    elif text_lower.startswith("cancel"):
        cmd_type = 7
        value_part = text_lower[7:]
        cmd_args = {"type": 0}
        if "download" in value_part or "1" in value_part:
            cmd_args = {"type": 1}
        if "upload" in value_part or "2" in value_part:
            cmd_args = {"type": 2}
        if "attachment" in value_part or "3" in value_part:
            cmd_args = {"type": 3}

    # 8 moved bellow 18

    # 9 - UPLOAD
    elif text_lower.startswith("upload"):
        cmd_type = 9
        cmd_args = {"path": text[7:]}

    # 10 - SPOIL
    elif text_lower.startswith("spoil"):
        cmd_type = 10
        forum = False
        try:
            num = max(int(text.split(" ")[1]) - 1, 0)
            cmd_args = {"num": num}
        except (IndexError, ValueError):
            pass

    # 11 - TOGGLE_THREAD_TREE
    elif text_lower.startswith("toggle_thread_tree"):
        cmd_type = 11
        forum = False

    # 12 - PROFILE_INFO
    elif text_lower.startswith("profile_info"):
        cmd_type = 12
        forum = False
        match = re.search(match_profile, text)
        if match:
            cmd_args = {"user_id": match.group(1)}

    # 13 - CHANNEL_INFO
    elif text_lower.startswith("channel_info"):
        cmd_type = 13
        close = False
        match = re.search(match_channel, text)
        if match:
            cmd_args = {"channel_id": match.group(1)}

    # 14 - SUMMARIES
    elif text_lower.startswith("summaries"):
        cmd_type = 14
        close = False
        match = re.search(match_channel, text)
        if match:
            cmd_args = {"channel_id": match.group(1)}

    # 15 - HIDE
    elif text_lower.startswith("hide"):
        cmd_type = 15
        match = re.search(match_channel, text)
        if match:
            cmd_args = {"channel_id": match.group(1)}

    # 16 - SEARCH
    elif text_lower.startswith("search "):
        cmd_type = 16
        forum = False
        search_text = text[7:].strip(" ")
        if not search_text:
            close = False
        cmd_args = {"search_text": search_text}

    # 17 - COPY_CHANNEL_LINK
    elif text_lower.startswith("copy_channel_link"):
        cmd_type = 17
        match = re.search(match_channel, text)
        if match:
            cmd_args = {"channel_id": match.group(1)}

    # 18 - COPY_MESSAGE_LINK
    elif text_lower.startswith("copy_message_link"):
        cmd_type = 18
        forum = False

    # 8 - COPY_MESSAGE
    elif text_lower.startswith("copy_message"):
        cmd_type = 8
        forum = False

    # 19 - GOTO_MENTION
    elif text_lower.startswith("goto_mention"):
        cmd_type = 19
        forum = False
        try:
            num = max(int(text.split(" ")[1]) - 1, 0)
            cmd_args = {"num": num}
        except (IndexError, ValueError):
            pass

    # 20 - STATUS
    elif text_lower.startswith("status"):
        cmd_type = 20
        text += " "
        if text.split(" ")[1].lower() in STATUS_STRINGS:
            cmd_args = {"status": text.split(" ")[1].lower()}
        else:
            try:
                num = int(text.split(" ")[1].lower()) - 1
                if num < len(STATUS_STRINGS):
                    cmd_args = {"status": STATUS_STRINGS[num]}
            except ValueError:
                pass

    # 21 - RECORD_VOICE_MESSAGE
    elif text_lower.startswith("record_voice_message"):
        cmd_type = 21
        forum = False
        text += " "
        cmd_args = {"cancel": text.split(" ")[1].lower() == "cancel"}

    # 22 - TOGGLE_MEMBER_LIST
    elif text_lower.startswith("toggle_member_list"):
        cmd_type = 22

    # 23 - REACT
    elif text_lower.startswith("react"):
        cmd_type = 23
        forum = False
        cmd_args = {"text": text[6:].strip(" ")}

    # 24 - SHOW_REACTIONS
    elif text_lower.startswith("show_reactions"):
        cmd_type = 24
        forum = False

    # 25 - GOTO
    elif text_lower.startswith(("goto", "xyzzy")):
        cmd_type = 25
        match = re.search(match_channel, text)
        if match:
            cmd_args = {"channel_id": match.group(1)}
        elif text_lower.startswith("xyzzy"):
            clear = "clear" if text_lower[5:].strip() == "clear" else ""
            cmd_args = {"channel_id": "special" + clear}
        else:
            cmd_type = 0
            cmd_args = {"value": 1}

    # 26 - VIEW_PFP
    elif text_lower.startswith("view_pfp"):
        cmd_type = 26
        forum = False
        match = re.search(match_profile, text)
        if match:
            cmd_args = {"user_id": match.group(1)}

    # 27 - CHECK_STANDING
    elif text_lower.startswith("check_standing"):
        cmd_type = 27

    # 28 - PASTE
    elif text_lower.startswith("paste"):
        cmd_type = 28

    # 29 - TOGGLE_MUTE
    elif text_lower.startswith("toggle_mute"):
        cmd_type = 29
        match = re.search(match_channel, text)
        if match:
            cmd_args = {"channel_id": match.group(1)}

    # 30 - TOGGLE_TAB
    elif text_lower.startswith("toggle_tab"):
        cmd_type = 30
        match = re.search(match_channel, text)
        if match:
            cmd_args = {"channel_id": match.group(1)}

    # 31 - SWITCH_TAB
    elif text_lower.startswith("switch_tab"):
        cmd_type = 31
        value_part = text_lower[11:]
        if "next" in value_part:
            cmd_args = {"num": "next"}
        elif "prev" in value_part:
            cmd_args = {"num": "prev"}
        else:
            try:
                num = int(text.split(" ")[1]) - 1
                cmd_args = {"num": num}
            except (IndexError, ValueError):
                cmd_type = 0

    # 32 - MARK_AS_READ
    elif text_lower.startswith("mark_as_read"):
        cmd_type = 32
        match = re.search(match_channel, text)
        if match:
            cmd_args = {"channel_id": match.group(1)}
        elif text.split(" ")[1] == "*":
            cmd_args = {"channel_id": "*"}

    # 33 - INSERT_TIMESTAMP
    elif text_lower.startswith("insert_timestamp"):
        cmd_type = 33
        date_string = text[17:].strip()
        if date_string.startswith("<t:") and date_string.endswith(">"):
            cmd_args = {"timestamp": date_string.strip()}
        else:
            try:
                timestamp = f"<t:{date_to_timestamp(date_string)}>"
                cmd_args = {"timestamp": timestamp}
            except (IndexError, ValueError):
                cmd_type = 0
                cmd_args = {"value": 1}

    # 34 - VOTE
    elif text_lower.startswith("vote"):
        cmd_type = 34
        forum = False
        try:
            num = max(int(text.split(" ")[1]) - 1, 0)
            cmd_args = {"num": num}
        except (IndexError, ValueError):
            cmd_type = 0
            cmd_args = {"value": 1}

    # 35 - SHOW_PINNED
    elif text_lower.startswith("show_pinned"):
        cmd_type = 35
        forum = False

    # 36 - PIN_MESSAGE
    elif text_lower.startswith("pin_message"):
        cmd_type = 36
        forum = False

    # 37 - PUSH_BUTTON
    elif text_lower.startswith("push_button"):
        cmd_type = 37
        forum = False
        try:
            num = max(int(text.split(" ")[1]) - 1, 0)
            cmd_args = {"num": num}
        except ValueError:
            name = text.split(" ")[1]
            cmd_args = {"name": name}
        except IndexError:
            cmd_type = 0
            cmd_args = {"value": 1}

    # 38 - STRING_SELECT
    elif text_lower.startswith("string_select"):
        cmd_type = 38
        forum = False
        match = re.search(match_string_select, text_lower)
        if match:
            num = max(match.group(1) - 1, 0)
            string = match.group(2)
            cmd_args = {"num": num, "text": string}
        else:
            cmd_type = 0
            cmd_args = {"value": 1}

    # 39 - DUMP_CHAT
    elif text_lower.startswith("dump_chat"):
        cmd_type = 39
        forum = False

    # 40 - SET_NOTIFICATIONS
    elif text_lower.startswith("set_notifications"):
        cmd_type = 40
        cmd_split = text.split(" ")
        have_id = False
        cmd_args = {"id": None, "setting": ""}
        if len(cmd_split) > 1:
            match = re.search(match_channel, cmd_split[1])
            if match:
                cmd_args["channel_id"] = match.group(1)
                have_id = True
        if len(cmd_split) > 1 + have_id:
            if cmd_split[1 + have_id].lower() in NOTIFICATION_VALUES:
                cmd_args["setting"] = cmd_split[1 + have_id].lower()
            else:
                cmd_type = 0
                cmd_args = {"value": 1}

    # 41 - GIF
    elif text_lower.startswith("gif"):
        cmd_type = 41
        search_text = text[4:].strip(" ")
        if not search_text:
            close = False
        cmd_args = {"search_text": search_text}

    # 42 - REDRAW
    elif text_lower.startswith("redraw"):
        cmd_type = 42

    # 43 - EXTERNAL_EDIT
    elif text_lower.startswith("external_edit"):
        cmd_type = 43

    # 44 - CUSTOM_STATUS/-EMOJI/-REMOVE
    elif text_lower.startswith("custom_status"):
        cmd_type = 44
        forum = False
        if text_lower.startswith("custom_status_emoji"):
            cmd_args = {"emoji": text[20:]}
            if len(text) <= 20:
                cmd_type = 0
                cmd_args = {"value": 1}
        elif text_lower.startswith("custom_status_remove"):
            pass
        else:
            cmd_args = {"text": text[14:]}
            if len(text) <= 14:
                cmd_type = 0
                cmd_args = {"value": 1}

    # 45 - BLOCK
    elif text_lower.startswith("block"):
        cmd_type = 45
        forum = False
        match = re.search(match_profile, text)
        if match:
            cmd_args = {
                "user_id": match.group(1),
                "ignore": "ignore" in text_lower,
            }
        else:
            cmd_type = 0
            cmd_args = {"value": 1}

    # 46 - SHOW_COMMAND_HISTORY
    elif text_lower.startswith("show_command_history"):
        cmd_type = 46
        close = False

    # 47 - TOGGLE_BLOCKED_MESSAGES
    elif text_lower.startswith("toggle_blocked_messages"):
        cmd_type = 47
        forum = False

    # 48 - VOICE_START_CALL
    elif text_lower.startswith("voice_start_call"):
        cmd_type = 48
        forum = False

    # 49 - VOICE_ACCEPT_CALL
    elif text_lower.startswith("voice_accept_call"):
        cmd_type = 49

    # 50 - VOICE_LEAVE_CALL
    elif text_lower.startswith("voice_leave_call"):
        cmd_type = 50

    # 51 - VOICE_REJECT_CALL
    elif text_lower.startswith("voice_reject_call"):
        cmd_type = 51

    # 52 - VOICE_SET_VOLUME_INPUT
    elif text_lower.startswith("voice_set_volume_input"):
        cmd_type = 52
        close = 2
        try:
            parts = text.split()
            if len(parts) > 1:
                num_piece = parts[1]
                num = abs(int(num_piece))
                increment = 0
                if "+" in num_piece:
                    increment = 1
                if "-" in num_piece:
                    increment = -1
            else:
                num, increment = None, None
            cmd_args = {"value": num, "increment": increment}
        except (IndexError, ValueError):
            cmd_type = 0
            cmd_args = {"value": 1}

    # 53 - VOICE_SET_VOLUME_OUTPUT
    elif text_lower.startswith("voice_set_volume_output"):
        cmd_type = 53
        close = 2
        try:
            parts = text.split()
            if len(parts) > 1:
                num_piece = parts[1]
                num = abs(int(num_piece))
                increment = 0
                if "+" in num_piece:
                    increment = 1
                if "-" in num_piece:
                    increment = -1
            else:
                num, increment = None, None
            cmd_args = {"value": num, "increment": increment}
        except (IndexError, ValueError):
            cmd_type = 0
            cmd_args = {"value": 1}

    # 54 - VOICE_LIST_CALL
    elif text_lower.startswith("voice_list_call"):
        cmd_type = 54
        close = False

    # 55 - VOICE_SET_INPUT_DEVICE
    elif text_lower.startswith("voice_set_input_device"):
        cmd_type = 55
        name = text[23:].strip(" ")
        if name:
            cmd_args = {"name": name}
        else:
            cmd_type = 0
            cmd_args = {"value": 1}

    # 56 - VOICE_SET_VOLUME_USER
    elif text_lower.startswith("voice_set_volume_user"):
        cmd_type = 56
        close = 2
        match = re.search(match_profile, text)
        user_id = match.group(1) if match else None
        if match:
            text = re.sub(match_profile, "", text, count=1)
            text = text.replace("  ", " ")
        try:
            parts = text.split()
            if len(parts) > 1:
                num_piece = parts[1]
                num = abs(int(num_piece))
                increment = 0
                if "+" in num_piece:
                    increment = 1
                if "-" in num_piece:
                    increment = -1
            else:
                num, increment = None, None
            cmd_args = {"value": num, "increment": increment, "user_id": user_id}
        except (IndexError, ValueError):
            cmd_type = 0
            cmd_args = {"value": 1}

    # 57 - VIEW_EMOJI
    elif text_lower.startswith("view_emoji"):
        cmd_type = 57
        try:
            num = max(int(text.split(" ")[1]) - 1, 0)
            cmd_args = {"num": num}
        except (IndexError, ValueError):
            name = text[11:].strip(" ")
            cmd_args = {"name": name}

    # 58 - QUIT
    elif text_lower.split(" ")[0] == "quit":
        cmd_type = 58

    # 59 - MARK_AS_UNREAD
    elif text_lower.split(" ")[0] == "mark_as_unread":
        cmd_type = 59
        forum = False

    # 60 - TOGGLE_THREAD
    elif text_lower.split(" ")[0] == "toggle_thread":
        cmd_type = 60
        forum = False

    # 61 - GAME_DETECTION_BLACKLIST
    elif text_lower.split(" ")[0] == "game_detection_blacklist":
        cmd_type = 61
        name = text[25:].strip(" ")
        if name:
            cmd_args = {"name": name}
        else:
            cmd_type = 0
            cmd_args = {"value": 1}

    # 62 - OPEN_CONFIG_DIR
    elif text_lower.split(" ")[0] == "open_config_dir":
        cmd_type = 62

    # 63 - SEND_MESSAGE
    elif text_lower.split(" ")[0] == "send_message":
        cmd_type = 63
        channel_id = None
        reply_id = None
        ping = True
        attachments = []
        length = len(text_lower)
        i = 13
        while i < length and text[i] == " ":   # skip spaces
            i += 1
        while i < length:
            if text.startswith("--channel_id=", i):
                i += len("--channel_id=")
                value, i = read_value(text, i)
                try:
                    int(value)
                    channel_id = value
                except ValueError:
                    match = re.search(match_channel, value)
                    if match:
                        channel_id = match.group(1)
            elif text.startswith("--reply_id=", i):
                i += len("--reply_id=")
                reply_id, i = read_value(text, i)
            elif text.startswith("--ping=", i):
                i += len("--ping=")
                value, i = read_value(text, i)
                ping = value.lower() == "true"
            elif text.startswith("--attachment=", i):
                i += len("--attachment=")
                value, i = read_value(text, i)
                attachments.append(value)
            else:
                break
            while i < length and text[i] == " ":   # skip spaces
                i += 1
        content = text[i:].lstrip()
        cmd_args = {
            "content": content,
            "channel_id": channel_id,
            "reply_id": reply_id,
            "ping": ping,
            "attachments": attachments,
        }

    # 64 - COPY_LINK
    elif text_lower.startswith("copy_link"):
        cmd_type = 64
        forum = False
        try:
            num = max(int(text.split(" ")[1]) - 1, 0)
            cmd_args = {"num": num}
        except (IndexError, ValueError):
            pass

    # 65 - TOGGLE_AFK
    elif text_lower.startswith("toggle_afk"):
        cmd_type = 65

    # 66 - 666
    elif text_lower.startswith("666"):
        cmd_type = 66

    # 67 - TOGGLE_SNOW
    elif text_lower.startswith("toggle_snow"):
        cmd_type = 67

    # 68 - REMOVE_ALL_TABS
    elif text_lower.startswith("remove_all_tabs"):
        cmd_type = 68

    # 69 - COLLAPSE_ALL_EXCEPT
    elif text_lower.startswith("collapse_all_except"):
        cmd_type = 69
        value_part = text_lower[20:].strip(" ")
        if value_part == "current":
            cmd_args = {"value": 2}
        elif value_part == "selected":
            cmd_args = {"value": 0}
        elif value_part == "above":
            cmd_args = {"value": 1}
        elif value_part == "below":
            cmd_args = {"value": -1}

    # 70 - TREE_SELECT
    elif text_lower.startswith("tree_select"):
        cmd_type = 70
        all_args = text_lower[12:].strip(" ").split(" ")
        cmd_args = {
            "type": "server" in all_args,
            "value": "prev" in all_args,
        }

    # 71 - CHECK_FOR_UPDATES
    elif text_lower.startswith("check_for_updates"):
        cmd_type = 71
        cmd_args = {"open": "open" in text_lower}

    # 72 - INSTALL_EXTENSION
    elif text_lower.startswith("install_extension"):
        cmd_type = 72
        cmd_args = {"text": text[18:]}

    # 74 - RESIZE_POPUP_WINDOW
    elif text_lower.startswith("resize_popup_window"):
        cmd_type = 74
        try:
            num = int(text.split(" ")[1])
            cmd_args = {"value": num}
        except (IndexError, ValueError):
            cmd_type = 0
            cmd_args = {"value": 1}

    # 75 - DUMP_ROLES
    elif text_lower.startswith("dump_roles"):
        cmd_type = 75

    # 76 - SHOW_STATS
    elif text_lower.startswith("show_stats"):
        cmd_type = 76
        close = False

    # 77 - TOGGLE_TREE
    elif text_lower.startswith("toggle_tree"):
        cmd_type = 77

    # 78 - GENERATE_INVITE
    elif text_lower.startswith("generate_invite"):
        cmd_type = 78
        forum = False
        max_age = 604800
        max_uses = 0
        text_split = text_lower.split(" ")
        text_split = list(filter(None, text_split))
        if len(text_split) >= 2:
            new_max_age = time_string_seconds(text_split[1])
            if new_max_age is not None:
                max_age = new_max_age
        if len(text_split) >= 3:
            try:
                max_uses = int(text_split[2])
            except ValueError:
                pass

        cmd_args = {
            "max_age": max_age,
            "max_uses": max_uses,
        }

    # 79 - SHOW_LOG
    elif text_lower.startswith("show_log"):
        cmd_type = 79

    # 80 - COPY_ATTACHMENT
    elif text_lower.startswith("copy_attachment"):
        cmd_type = 80
        forum = False

    # 81 - RENAME_FOLDER
    elif text_lower.startswith("rename_folder"):
        cmd_type = 81
        name = text[14:].strip(" ")
        if name:
            cmd_args = {"name": name}
        else:
            cmd_type = 0
            cmd_args = {"value": 1}

    # 82 - SEND_AS_FILE
    elif text_lower.startswith("send_as_file"):
        cmd_type = 82
        forum = False

    # 83 - SWITCH_PROFILE
    elif text_lower.startswith("switch_profile"):
        cmd_type = 83
        try:
            cmd_args = {"value": max(int(text[15:]) - 1, 0)}
        except ValueError:
            cmd_args = {"value": text[15:].strip()}

    # 84 - FAVORITE_EMOJI
    elif text_lower.startswith("favorite_emoji"):
        cmd_type = 84
        emoji = text[15:].strip(" ")
        if emoji:
            cmd_args = {"text": emoji}
        else:
            cmd_type = 0
            cmd_args = {"value": 1}

    # 85 - PLAY_IN_NATIVE
    elif text_lower.startswith("play_in_native"):
        cmd_type = 85
        forum = False
        try:
            num = max(int(text.split(" ")[1]) - 1, 0)
            cmd_args = {"num": num}
        except (IndexError, ValueError):
            pass

    # 86 - ABOUT
    elif text_lower.startswith("about"):
        cmd_type = 86

    # 87 - TOGGLE_PINNED
    elif text_lower.startswith("toggle_pinned"):
        cmd_type = 87
        match = re.search(match_channel, text)
        if match:
            cmd_args = {"channel_id": match.group(1)}

    # 88 - VOICE_PLAY_VIDEO
    elif text_lower.startswith("voice_play_video"):
        cmd_type = 88
        match = re.search(match_profile, text)
        if match:
            cmd_args = {"user_id": match.group(1)}

    # 89 - VOICE_QUIT_VIDEO
    elif text_lower.startswith("voice_quit_video"):
        cmd_type = 89

    # 90 - VOICE_ENABLE_CAMERA
    elif text_lower.startswith("voice_enable_camera"):
        cmd_type = 90
        name = text[20:].strip(" ")
        if name:
            cmd_args = {"name": name}

    # 91 - VOICE_DISABLE_CAMERA
    elif text_lower.startswith("voice_disable_camera"):
        cmd_type = 91

    # 92 - SETTINGS/SETTINGS-THEME/KEYBINDING/EXTENSION_MANAGER/VUMETER/COLOR_PALETTE/DOCUMENTATION
    elif text_lower.startswith("settings"):
        cmd_type = 92
        cmd_args = {"ui": 2 if text_lower.startswith("settings_theme") else 1}
    elif text_lower.startswith("keybinding"):
        cmd_type = 92
        cmd_args = {"ui": 3}
    elif text_lower.startswith("extensions_manager"):
        cmd_type = 92
        cmd_args = {"ui": 4}
    elif text_lower.startswith("vumeter"):
        cmd_type = 92
        cmd_args = {"ui": 5}
    elif text_lower.startswith("color_palette"):
        cmd_type = 92
        cmd_args = {"ui": 6}
    elif text_lower.startswith("documentation") or text_lower.startswith("help"):
        cmd_type = 92
        cmd_args = {"ui": 7}

    # 93 - REMOVE_ATTACHMENT
    elif text_lower.startswith("remove_attachment"):
        cmd_type = 93
        forum = False
        try:
            num = max(int(text.split(" ")[1]) - 1, 0)
            cmd_args = {"num": num}
        except (IndexError, ValueError):
            pass

    if not forum:
        cmd_type += 1000

    return cmd_type, cmd_args, close
