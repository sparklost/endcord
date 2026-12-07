# endcord - Copyright (C) 2025-2026 SparkLost. All Rights Reserved.
# Source-available under the Endcord License. See LICENSE for terms.
# Redistribution of modified versions is not permitted.

import curses
import sys

SYSTEM_COLORS = (
    (0, 0, 0), (128, 0, 0), (0, 128, 0), (128, 128, 0),
    (0, 0, 128), (128, 0, 128), (0, 128, 128), (192, 192, 192),
    (128, 128, 128), (255, 0, 0), (0, 255, 0), (255, 255, 0),
    (0, 0, 255), (255, 0, 255), (0, 255, 255), (255, 255, 255),
)
CUBE_LEVELS = (0, 95, 135, 175, 215, 255)


def xterm_to_rgb(x):
    """Convert xterm256 color code to rgb tuple"""
    if x < 16:
        return SYSTEM_COLORS[x]
    if x < 232:
        x -= 16
        return (CUBE_LEVELS[x // 36], CUBE_LEVELS[(x // 6) % 6], CUBE_LEVELS[x % 6])
    gray = 8 + (x - 232) * 10
    return (gray, gray, gray)


# colors is a tuple of rgb tuples, where index is 8bit ANSI color code
# palette is a flat tuple of rgb values
# palette_short is palette without first 16 colors, used in pillow's putpalette
colors = tuple(xterm_to_rgb(x) for x in range(256))
palette = tuple(channel for color in colors for channel in color)
palette_short = palette[16*3:]


def argmin(values):
    """Return index of smallest value in a list"""
    return min(range(len(values)), key=values.__getitem__)


def closest_color(rgb):
    """
    Find closest 8bit xterm256 color to provided rgb tuple color.
    Return ANSI code and rgb color.
    """
    r, g, b = rgb
    distances = []
    for i, (cr, cg, cb) in enumerate(colors):
        dr = r - cr
        dg = g - cg
        db = b - cb
        distances.append(dr*dr + dg*dg + db*db)   # doing it like this for better performance
    index = argmin(distances)
    return index, colors[index]


def int_to_rgb(int_color):
    """Convert integer color string to rgb tuple"""
    return (
        (int_color >> 16) & 255,   # r
        (int_color >> 8) & 255,   # g
        int_color & 255,   # b
    )


def hex_to_rgb(hex_str):
    """Convert hexadecimal color string to rgb tuple"""
    hex_str = hex_str.lstrip("#")
    return tuple(int(hex_str[i : i + 2], 16) for i in (0, 2, 4))


def parse_color(data):
    """Parse (r, g, b) and '#123abc' color formats and convert to 8-bit ansi"""
    if isinstance(data, list):
        for i, value in enumerate(data):
            data[i] = parse_color(value)
    if isinstance(data, int):   # already ansi
        return data
    if isinstance(data, tuple) and len(data) == 3:   # rgb tuple
        return closest_color(data)[0]
    if isinstance(data, str) and data.startswith("#"):   # hex string
        return closest_color(hex_to_rgb(data))[0]
    return data


def convert_role_colors(all_roles, guild_id=None, role_id=None, default=-1):
    """
    For all roles, in all guilds, convert integer color format into rgb tuple color and closest 8bit ANSI color code.
    If ANSI code is 0, then use default color.
    Optionally update only one guild and/or one role.
    """
    for guild in all_roles:
        if guild_id and guild["guild_id"] != guild_id:
            continue
        for role in guild["roles"]:
            if role_id and role["id"] != role_id:
                continue
            color = role["color"]
            if color == 0:
                ansi = default
            else:
                rgb = int_to_rgb(color)
                ansi = closest_color(rgb)[0]
            role["color"] = ansi
            if role_id:
                break
        if guild_id:
            break

    return all_roles


# use cython if available, ~20 times faster
try:
    from endcord_cython.color import convert_role_colors as convert_role_colors_cython
    def convert_role_colors(all_roles, guild_id=None, role_id=None, default=-1):
        """
        For all roles, in all guilds, convert integer color format into rgb tuple color and closest 8bit ANSI color code.
        If ANSI code is 0, then use default color.
        Optionally update only one guild and/or one role.
        """
        return convert_role_colors_cython(all_roles, colors, guild_id, role_id, default)
except ImportError:
    pass


def check_color(color):
    """Check if color format is valid and repair it"""
    color_new = color[:]
    if color_new is None:
        return [-1, -1]
    if color_new[0] is None:
        color_new[0] = -1
    elif color_new[1] is None:
        color_new[1] = -1
    return color_new


def check_color_formatted(color_format):
    """
    Check if color format is valid and repair it.
    Replace -2 values for non-default colors with default for this format.
    """
    color_format_new = [row[:] for row in color_format] if color_format is not None else None
    if color_format_new is None:
        return [[-1, -1]]
    for color in color_format_new[1:]:
        if color[0] == -2:
            color[0] = color_format_new[0][0]
        color[2] = max(color[2], 0)
        color[3] = max(color[3], 0)
    return color_format_new


def extract_colors(config):
    """Extract simple colors from config if any value is None, default is used"""
    return (   # DO NOT CHANGE ORDER
        check_color(config["color_default"]),   # 0
        check_color(config["color_chat_mention"]),
        check_color(config["color_chat_blocked"]),
        check_color(config["color_chat_deleted"]),   # 3
        check_color(config["color_chat_pending"]),
        check_color(config["color_chat_separator"]),
        check_color(config["color_chat_code"]),   # 6
        check_color(config["color_chat_standout"]),
        check_color(config["color_extra_window_low"]),   # color_extra_window is loaded in tui
        check_color(config["color_extra_window_standout"]),   # 9
        check_color(config["color_chat_one_reaction"]),
        check_color(config["color_chat_my_reaction"]),

    )


def extract_colors_formatted(config):
    """Extract complex formatted colors from config"""
    return (   # DO NOT CHANGE ORDER
        check_color_formatted(config["color_format_message"]),   # 0 10
        check_color_formatted(config["color_format_message_grouped"]),   # 1 11
        check_color_formatted(config["color_format_newline"]),   # 2 12
        check_color_formatted(config["color_format_reply"]),   # 3 13
        check_color_formatted(config["color_format_reactions"]),   # 4 14
        check_color_formatted(config["color_format_interaction"]),   # 5 15
        # not complex but is here so it can be initialized for alt bg color
        [check_color(config["color_chat_edited"])],   # 6 16
        [check_color(config["color_chat_url"])],   # 7 17
        [check_color(config["color_chat_spoiler"])],   # 8 18
        check_color_formatted(config["color_format_forum"]),   # 9 19
    )


def draw_border(screen, corners, color):
    """Draw border at screen borders with custom corners"""
    h, w = screen.getmaxyx()
    try:
        screen.hline(0, 1, curses.ACS_HLINE, w - 2, curses.color_pair(color))
        screen.hline(h - 1, 1, curses.ACS_HLINE, w - 2, curses.color_pair(color))
        screen.vline(1, 0, curses.ACS_VLINE, h - 2, curses.color_pair(color))
        screen.vline(1, w - 1, curses.ACS_VLINE, h - 2, curses.color_pair(color))
        screen.addstr(0, 0, corners[0], curses.color_pair(color))
        screen.addstr(0, w - 1, corners[2], curses.color_pair(color))
        screen.addstr(h - 1, 0, corners[1], curses.color_pair(color))
        screen.addstr(h - 1, w - 1, corners[3], curses.color_pair(color))
    except curses.error:   # errors randomly when resizing
        pass


def color_palette_tui(screen, config):
    """Show all available colors and their codes, wait for input, then exit"""
    curses.use_default_colors()
    curses.curs_set(0)
    corners = None if config["compact"] else config["border_corners"]
    if corners:
        draw_border(screen, corners, 0)
    draw_bg = False
    while True:
        for i in range(1, curses.COLORS):
            if draw_bg:
                curses.init_pair(i, 232, i)
            else:
                curses.init_pair(i, i, -1)
        screen.addstr(1, 1, "Press Space to toggle fg/bg, any other key to close")
        h, w = screen.getmaxyx()
        x = 1 + bool(corners)
        y = 3
        for i in range(0, curses.COLORS):
            screen.addstr(y, x, "0" * (3 - len(str(i))) + str(i), curses.color_pair(i))
            x += 5
            if x + 3 + bool(corners) > w:
                y += 1
                x = 1 + bool(corners)
            if y >= h:
                break

        key_code = screen.getch()
        if key_code in (32, "SPACE"):
            draw_bg = not draw_bg
        elif key_code not in ("RESIZE", "FOCUS_IN", "FOCUS_OUT", "CTRL", "ALT", "SHIFT") and not isinstance(key_code, tuple):
            break


def color_palette(config):
    """Run color palette app"""
    try:
        curses.wrapper(color_palette_tui, config)
    except curses.error as e:
        if str(e) == "addwstr() returned ERR":
            sys.exit("There was no enough space to render the TUI, please increase the terminal size")
        return config, False
