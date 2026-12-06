# endcord - Copyright (C) 2025-2026 SparkLost. All Rights Reserved.
# Source-available under the Endcord License. See LICENSE for terms.
# Redistribution of modified versions is not permitted.

SEARCH_HELP_TEXT = """from:user_id
mentions:user_id
has:link/embed/file/video/image/sound/sticker
before:date (format: 2015-01-01)
after:date (format: 2015-01-01)
in:channel_id
pinned:true/false"""

COMMAND_ASSISTS = (
    ("goto <#[channel_id]> - go to specified channel/server/category/DM", "goto"),
    ("view_pfp *<@[user_id]> - view specified or selected users pfp", "view_pfp"),
    ("react *[reaction] - show prompt or react to message", "react"),
    ("status *[value] - change status: 1/online, 2/idle, 3/dnd, 4/invisible", "status"),
    ("open_link *[num] - open selected link or specify index if multiple are on same line", "open_link"),
    ("copy_link *[num] - copy selected link to clipboard or specify index if multiple are on same line", "copy_link"),
    ("download *[num] - download selected attachment", "download"),
    ("play *[num] - play selected attachment", "play"),
    ("search *[query] - prompt for message search or search provided string", "search"),
    ("gif *[query] - prompt for gif search or search provided string", "gif"),
    ("upload *[path] - prompt to upload attachment or use provided path", "upload"),
    ("profile_info *<@[user_id]> - view profile of selected or specified user", "profile_info"),
    ("channel_info *<#[channel_id]> - view info of selected or specified channel", "channel_info"),
    ("summaries *<#[channel_id]> - view summaries of selected or specified channel", "summaries"),
    ("hide *<#[channel_id]> - view info of selected or specified channel", "hide"),
    ("toggle_mute *<#[channel_id]> - toggle mute state of selected or specified channel", "toggle_mute"),
    ("mark_as_read *<#[channel_id]> - mark selected or specified channel/server/category/DM/* as read", "mark_as_read"),
    ("mark_as_unread - mark selected message as unread", "mark_as_unread"),
    ("copy_message - copy selected message text", "copy_message"),
    ("copy_attachment - download and copy selected attachment to clipboard", "copy_attachment"),
    ("spoil *[num] - reveal one by one spoiler in selected message, or specific index", "spoil"),
    ("copy_channel_link *<#[channel_id]> - store channel link in clipboard", "copy_channel_link"),
    ("copy_message_link - store selected message link in clipboard", "copy_message_link"),
    ("goto_mention *[num] - go to channel/message mention in selected message", "goto_mention"),
    ("cancel *[download/1/upload/2/attachment/3] - cancel all downloads and/or uploads", "cancel"),
    ("remove_attachment *[num] - remove selected attachment or embed", "remove_attachment"),
    ("external_edit - open external editor to type message in it", "external_edit"),
    ("toggle_member_list - toggle member list", "toggle_member_list"),
    ("toggle_tree - toggle channel tree", "toggle_tree"),
    ("toggle_thread - join/leave currently open thread", "toggle_thread"),
    ("toggle_thread_tree - join/leave selected thread in tree", "toggle_thread_tree"),
    ("bottom - go to chat bottom", "bottom"),
    ("goto_reply - go to message that selected message is replying to", "goto_reply"),
    ("show_reactions - show reactions details for selected message", "show_reactions"),
    ("show_pinned - show pinned messages for current channel", "show_pinned"),
    ("pin_message - pin selected message to current channel", "pin_message"),
    ("push_button [num/name] - push button on interactive app message", "push_button"),
    ("string_select [string] - select string on interactive app message", "string_select"),
    ("toggle_tab *<#[channel_id]> - toggle tabbed state for selected or specified channel;", "toggle_tab"),
    ("switch_tab [num/next/prev] - switch to specified tab by its number", "switch_tab"),
    ("remove_all_tabs - remove all tabbed channels", "remove_all_tabs"),
    ("vote [num] - vote for specified answer index on active poll message", "vote"),
    ("paste - paste image or file as attachment or text from clipboard", "paste"),
    ("record_voice_message [cancel] - start/stop/cancel recording voice message", "record_voice_message"),
    ("insert_timestamp [time]/[timestamp] - insert timestamp, use assist for more options", "insert_timestamp"),
    ("set_notifications *<#[channel_id]> ... - show and modify server/channel notification settings", "set_notifications"),
    ("custom_status [string] - set custom status text", "custom_status"),
    ("custom_status_emoji [emoji] - set custom status emoji", "custom_status_emoji"),
    ("custom_status_remove - remove custom status", "custom_status_remove"),
    ("toggle_afk - toggle afk state; if afk, mobile devices will receive notifications", "toggle_afk"),
    ("block *ignore *<@[user_id]> - toggle block/ignore provided user or message", "block"),
    ("toggle_blocked_messages - toggle showing messages from blocked users in chat", "toggle_blocked_messages"),
    ("view_emoji *[emoji/num] - download specified custom emoji and show it in media player", "view_emoji"),
    ("favorite_emoji [emoji] - add/remove emoji from local favorites", "favorite_emoji"),
    ("play_in_native *[num] - play selected attachment in native media player", "play_in_native"),
    ("voice_start_call - start voice call in currently open DM", "voice_start_call"),
    ("voice_accept_call - accept incoming voice call", "voice_accept_call"),
    ("voice_leave_call - leave current voice call", "voice_leave_call"),
    ("voice_reject_call - silence incoming call or cancel outgoing call", "voice_reject_call"),
    ("voice_list_call - show all call participants and their states in an updated list", "voice_list_call"),
    ("voice_set_volume_input *[0-100] - change volume for input devices in voice call", "voice_set_volume_input"),
    ("voice_set_volume_output *[0-100] - change volume for output devices in voice call", "voice_set_volume_output"),
    ("voice_set_volume_user *[value] <@[user_id]> - change volume for user in current voice call", "voice_set_volume_user"),
    ("voice_set_input_device [name] - change sound input device", "voice_set_input_device"),
    ("voice_play_video *[user_id] - play video from specified user in a voice call", "voice_play_video"),
    ("voice_quit_video - stop playing video in a voice call", "voice_quit_video"),
    ("voice_enable_camera *[device] - start sharing video in a voice call", "voice_enable_camera"),
    ("voice_disable_camera - stop sharing video in a voice call", "voice_disable_camera"),
    ("send_as_file - upload currently typed text as txt file attachment", "send_as_file"),
    ("generate_invite *[duration] *[limit] - generate invite to current server, default is 7 days", "generate_invite"),
    ("rename_folder [name] - rename selected folder in tree", "rename_folder"),
    ("toggle_pinned *<#[channel_id]> - toggle pinned state for selected channel in tree", "toggle_pinned"),
    ("resize_popup_window [num/-1/+1] - resize extra window", "resize_popup_window"),
    ("collapse_all_except *[option] - collapse all servers in tree except specific [option]", "collapse_all_except"),
    ("tree_select *[server/channel], *[next/prev] - select next or previous server or channel in tree", "tree_select"),
    ("show_command_history - show client-side command history", "show_command_history"),
    ("check_standing - check account standing, anything non-100 is concerning", "check_standing"),
    ("game_detection_blacklist [game] - toggle blacklist for games detected in past 7 days", "game_detection_blacklist"),
    ("send_message * - see commands documentation for options", "send_message"),
    ("redraw - redraw UI if it ever gets messed up", "redraw"),
    ("switch_profile [name/num] - switch to different local profile", "switch_profile"),
    ("check_for_updates *open - check endcord and extensions for updates and open gh release", "check_for_updates"),
    ("install_extension *[url] - install extension from specified git url or update all", "install_extension"),
    ("open_config_dir - open config directory with system file manager", "open_config_dir"),
    ("show_log - show live log", "show_log"),
    ("show_stats - show current client stats", "show_stats"),
    ("dump_chat - dump current chat to unique json file", "dump_chat"),
    ("dump_roles - dump current server roles to unique json file", "dump_roles"),
    ("set [key] = [value] - change settings and save them.", "set"),
    ("settings - open settings editor", "settings"),
    ("settings_theme - open theme editor", "settings_theme"),
    ("keybinding - open keybinding editor", "keybinding"),
    ("extensions_manager - open extensions manager", "extensions_manager"),
    ("vumeter - open interactive silence detection configuration", "vumeter"),
    ("color_palette - open interactive color palette", "color_palette"),
    ("documentation - open documentation viewer", "documentation"),
    ("about - show info about endcord", "about"),
    ("quit - quit endcord", "quit"),
)

ABOUT = """# ABOUT
Endcord %ver
Feature rich discord TUI client
Official source:
https://github.com/sparklost/endcord

# CREDITS
Created by SparkLost
Copyright (C) 2025-%year SparkLost. All Rights Reserved.

# BUILD INFO
%build

# DISCLAIMER
Using third-party client is against Discords Terms of Service and may cause your account to be banned!
Use endcord at your own risk!


# LICENSE
Copyright (C) 2025-%year SparkLost. All Rights Reserved.

"Software" refers to the source code, documentation, and all associated files
in this repository.
"Unmodified" means the Software in its original form, as published by the
copyright holder, with no modifications, additions or deletions.
"Binary" means any compiled, packaged, or otherwise transformed version of
the Software produced directly from Unmodified Software through normal build,
compilation, optimization, linking, or packaging processes, without modifying
the original source code or other original materials.
"you" means the licensee of rights set out in this license.
"Review" means to access, read, analyze, test the Software without copying,
storing, or redistributing it.

You are permitted to:
  1. Review the Software.
  2. Redistribute the Unmodified Software, provided this license and copyright
     notice are included in full.
  3. Compile and redistribute Binaries built from the Unmodified Software,
     provided this license and copyright notice are included in full.

You may not:
  1. Modify the Software and distribute the modified version in any form.
  2. Use the Software or any part of it in another project without explicit
     written permission from the copyright holder.
  3. Sublicense or sell the Software or Binaries.

This license applies only to materials owned by the copyright holder.
Third-party materials included with, distributed alongside, or used by the
Software remain subject to their respective licenses and terms.

THIS SOFTWARE IS PROVIDED "AS-IS", WITHOUT ANY WARRANTY, EXPRESS OR IMPLIED,
INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
IN NO EVENT SHALL THE AUTHOR OR COPYRIGHT HOLDER BE LIABLE FOR ANY DAMAGES,
LOSSES, CLAIMS, OR OTHER LIABILITY ARISING FROM, OUT OF, OR IN CONNECTION
WITH THE SOFTWARE OR ITS USE, WHETHER DIRECTLY OR INDIRECTLY.
"""
