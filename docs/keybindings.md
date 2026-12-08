## Keybindings

### Tree
- `Ctrl+Up/Down` - Move up/down in channel tree
- `Ctrl+Space` - Collapse or expand category/server in tree or enter channel
- `Alt+T` - Toggle channel tree visibility
- `Alt+H` - Collapse or expand channel with threads in tree
- `Alt+J` - Join or leave selected thread in tree
- `Alt+I` - View selected channel info
- `Ctrl+T` - Toggle tabbed state for selected channel in tree

### Input line
- `Left/Right` - Move cursor one character left/right
- `Ctrl+Left/Right` - Move cursor one word left/right
- `Home/End` - Move cursor to start/end of input line
- `Shift+Left/Right` - Select one character left/right
- `Ctrl+Shift+Left/Right` - Select one word left/right
- `Shift+Home/End` - Select to start/end of input lin
- `Alt+[` / `Alt+]` - Fix previous/next mispelled word
- `Ctrl+N` - Insert newline in input line (warning `Shift+Enter` doesn't work in terminals)
- `Alt+Z` - Undo last input change
- `Alt+Shift+Z` - Redo last undone input change
- `Alt+A` - Select all text in input line
- `Alt+C` - Copy selection in input line, otherwise copy selected message in the chat
- `Alt+X` - Cut selected text in input line
- `Ctrl+V` - Smart paste - paste text or file as attachment
- `Ctrl+Backspace` - Delete word backwards
- `Ctrl+Del` - Delete word forwards

### Chat
- `Enter` - Send message
- `Arrow-Up/Down` - Navigate up/down in chat or popup window if its open and setting `assist_swap_bindings = True`
- `Ctrl+R` - Reply to selected message
- `Ctrl+E` - Edit selected message
- `Ctrl+D` - Delete selected message
- `Ctrl+P` - Toggle reply ping when replying
- `Ctrl+B` - Scroll back to chat bottom
- `Ctrl+G` - Jump to replied message
- `Ctrl+L` - Download selected attachment
- `Ctrl+U` - Upload attachments
- `Ctrl+O` - Open selected link in browser
- `Ctrl+W` - View selected attachment (image, gif, video, audio) in media player
- `Alt+S` - Reveal one spoiler in selected messages
- `Ctrl+F` - Search messages in current server
- `Alt+F` - Search GIFs
- `Alt+P` - View user profile for selected message
- `Alt+R` - Add reaction to selected message
- `Alt+W` - Show reactions details for selected message
- `Alt+N` - Show pinned messages in current channel
- `Ctrl+Shift+V` - This is common terminal binding to paste text, better use: `Ctrl+V` binding for smart paste

### Popup line
- `Alt+<` - Previous uploaded/uploading attachment
- `Alt+>` - Next uploaded/uploading attachment

### Popup window
- `Alt+Up/Down` - Navigate up/down in popup window, or member list if no popup window / chat if popup window is open and setting `assist_swap_bindings = True`
- `Alt+Enter` - Select item in popup window / member list
- `Alt+V` - Preview selected file in upload assist or when searching gif or attachments ready to send

### Media player controls
- `escape` - quit
- `Space` - Pause or resume media playback
- `Z` - Replay media
- `Left/Right` - Seek forward/backward in media
- `Up/Down` - Increase/Decrease media volume

### Other
- `Ctrl+/` - Open command palette
- `Ctrl+X` - Cancel all downloads and uploads
- `Alt+D` - Cycle user status (online/away/DnD/invisible)
- `Alt+M` - Toggle member list visibility
- `Alt+NUM` - Switch to tab by number (1-9), `NUM` is 1-9 in number row, not numeric keypad!
- `Alt+E` - Open external editor to write message
- `Ctrl+C` - Quit application
- `Enter` - Open selected post in forum
- `Escape` - Close assist, exit command mode, cancel...

### Default command-bindings (macros)
- `Alt+Left/Right` - Switch to previous/next tabbed channel
- `Ctrl+K` - Open command palette and type `goto `
- `Shift+UP/DOWN` - Select previous/next server in tree and collapse all other servers except it
- `Ctrl+Y UP/DOWN` - Increase/Decrease vertical size of popup window by 1
- `Ctrl+Y C` - copy link to currently selected channel in tree
- `Ctrl+Y M` - copy link to currently selected message in chat
- `Ctrl+Y V` - Start/stop recording voice message (will be sent upon stopping)
- `Ctrl+Y A` - Toggle afk state
- `Ctrl+Y B` - Toggle visibility of messages from blocked users
- `Ctrl+Y H` - Show client-side command history
- `Alt+Q C` - Start/join a voice call (in dm or voice channel)
- `Alt+Q A` - Accept incoming DM voice call
- `Alt+Q Q` - Leave currently ongoing voice call
- `Alt+Q V` - Play video from first user that is streaming video (or selected user in open call list)
- `Alt+Q L` - Show all call participants and their states in an updated list
- `Alt+Q I` - Toggle voice call input volume (mute/unmute)
- `Alt+Q C-UP/DOWN` - Increase/decrease input volume by 10
- `Alt+Q M` - Toggle mute/unmute of selected user in open call list
- `Alt+Q UP/DOWN` - Increase/decrease call volume by 10 for selected user in open call list

### Push-To-Talk
Global push-to-talk is disabled by default. set `oush_to_talk` keybinding to enable it.  
Currently supported backends: Windows, Linux X11, Linux Wayland.  
Note: On wayland this will bring portal prompt for setting up a global hotkey.  

### OS specific keybindings
Some keybindings are used by terminals or OS itself, so they are by default rebound to something else.

### Windows:
- `Ctrl+A` - Expand selected categories and servers

### macOS:
- `Alt+O` - Open link in browser


## Mouse controls

### Single click on:
- All windows, in tree also: un/collapse
- Tabs (subtitle) line to switch tabs (only if exactly `format_title_line_r = "%tabs"` in config)
- Popup window title and drag it to resize it
- Scrollbar to move it there, or drag it
- Tree border to toggle its minimized state
- Member list border to toggle its minimized state
- Buttons in call UI, click on input/output volume values to toggle mute each, click on `VID` to open list of streaming users

### Double click on:
- Tree - un/collapse category/server or enter channel
- Popup window - select item
- Member list - view member profile
- Input line - select a word
- Tabs (subtitle) line - if tab is temporary (italics) will be made permanent

### Double click in chat on:
- Message time - start replying to message
- Message reply line - go to that message
- Username - view profile
- Reaction - toggle that reaction
- URL - open media / download file / open in browser
- Spoiler - reveal that spoiler
- User mention - view profile of mentioned user
- Channel - go to that channel
- Custom discord emoji - view that emoji in media player
- Message attachment - download attachment
- Inline image embed - open / play media

### Other
- Scroll up/down in all windows
- Middle click on channel in tree to add it to new tab
- Middle click on tab (in subtitle line) to remove it

On Windows, double click isn't working, use triple click instead.


## Configuring keybindings
There is UI for editing keybindings sheets. Run `endcord --keybinding` to open it or use `keybinding` command inside endcord.  
Still, read the following as it will help understand how keybindings work.  

### Standard keybindings
Keybindings are configured in separate sections in `config.ini`.  Main keybindings section is `[keybindings]`.  
Key combinations are saved as custom syntax (very similar to emacs), that can be generated by running `endcord -k`.  
Syntax: `Mod1-Mod2-Mod3-Key`. Mod2 and Mod3 are optional.  
Modifiers: `C` - Ctrl, `M` - Alt, `S` - Shift. Keys can be uppercase and lowercase, uppercase doesn't indicate shift.  
Special keys: `UP`/`DOWN`/`LEFT`/`RIGHT` - arrow keys, `"ENTER"`.  
`Ctrl+Shift+Key` combinations are not supported by most terminal emulators, but `Alt+Shift+Key` are.  
Keybindings can also be chained like this (maximum 2 bindings in chain, separated with space ` `):  
`"C-y M-e"` which means: press `Ctrl+Y` then `Alt+E`, or `"C-y S-UP"`...  
To specify multiple keybindings for same action put them in a tuple, eg.: `("C-y", "C-y M-e")`.  
Switch tab keybinding is special - `NUM` is placeholder for 1-9 number keys, eg.:`M-NUM` or `M-y NUM`.  

### Configuring vim mode keybindings
Keybindings for vim mode are configured in section `[vim_mode_bindings]` can be typed as characters but they must be in "". Eg.: `"edit" = "e"`.  
In vim mode bindings, lone capital letter means Shift+key.  
There is one special keybinding, used only in vim mode: `"insert_mode" = "i"`.  
Command bindings can also use vim mode bindings, but they must be typed as key codes in quotes!  

### Command keybinding (macros)
There is additional section `[command_bindings]`, used to make custom client command string or even macros executed when keybinding is pressed.  
Command keybinding is added like this: `"C-x" = "send_message Hello World!"`. This will execute that command when `Ctrl+X` is pressed.  
Note that all bindings must be inside quotes, even a single integer. To use same binding as standard keybindings, set standard keybinding to `None`.  
Alongside commands, standard keybinding names can be used here too. Eg. `"C-x" = "tree_up; tree_up"` will "press" tree_up binding twice.  
To execute multiple commands in a sequence, type them separated with `;` character. To use actual `;` character in command type it as `\;`.  
To send raw keycode, prefix it with `*`. Eg. `"tree_down; *C-ENTER; *H; *I; *ENTER"`.  
Special commands available only for command-bindings are documented in [Commands list](commands.md#command-bindings-only-commands).  


## Vim mode keybindings
- `i` - Enter insert mode

### Tree
- `K/J` - Move up/down in channel tree
- `Space` - Collapse or expand category/server in tree or enter channel
- `Unbound` - Toggle channel tree visibility
- `W` - Collapse or expand channel with threads in tree
- `O` - Join or leave selected thread in tree
- `I` - View selected channel info
- `t` - Toggle tabbed state for selected channel in tree

### Input line
- `h/l` - Move cursor one character left/right
- `b/w` - Move cursor one word left/right
- `Unbound/Unbound` - Move cursor to start/end of input line
- `Ctrl+h/l` - Select one character left/right
- `H/L` - Select one word left/right
- `Unbound/Unbound` - Select to start/end of input lin
- `Unbound/Unbound` - Fix previous/next mispelled word
- `Ctrl+N` - Insert newline in input line (warning `Shift+Enter` doesn't work in terminals)
- `u` - Undo last input change
- `Ctrl+R` - Redo last undone input change
- `a` - Select all text in input line
- `y` - Copy selection in input line, otherwise copy selected message in the chat
- `Y` - Cut selected text in input line
- `p` - Smart paste - paste text or file as attachment
- `X` - Delete word
- `Unbound` - Delete word forwards

### Chat
- `Enter` - Send message
- `k/j` - Navigate up/down in chat or popup window if its open and setting `assist_swap_bindings = True`
- `r` - Reply to selected message
- `e` - Edit selected message
- `d` - Delete selected message
- `P` - Toggle reply ping when replying
- `B` - Scroll back to chat bottom
- `g` - Jump to replied message
- `D` - Download selected attachment
- `U` - Upload attachments
- `o` - Open selected link in browser
- `v` - View selected attachment (image, gif, video, audio) in media player
- `S` - Reveal one spoiler in selected messages
- `f` - Search messages in current server
- `F` - Search GIFs
- `c` - View user profile for selected message
- `R` - Add reaction to selected message
- `A` - Show reactions details for selected message
- `n` - Show pinned messages in current channel

### Popup line
- `<` - Previous uploaded/uploading attachment
- `>` - Next uploaded/uploading attachment

### Popup window
- `,/.` - Navigate up/down in popup window, or member list if no popup window / chat if popup window is open and setting `assist_swap_bindings = True`
- `q` - Select item in popup window / member list
- `V` - Preview selected file in upload assist or when searching gif or attachments ready to send

### Other
- `:` - Open command palette
- `X` - Cancel all downloads and uploads
- `s` - Cycle user status (online/away/DnD/invisible)
- `m` - Toggle member list visibility
- `NUM` - Switch to tab by number (1-9), `NUM` is 1-9 in number row, not numeric keypad!
- `E` - Open external editor to write message
- `Q` - Quit application
- `Enter` - Open selected post in forum
- `Escape` - Close assist, exit command mode, cancel...
