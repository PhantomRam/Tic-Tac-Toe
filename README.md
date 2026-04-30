# Tic Tac Toe Game with GUI Chat

A Python Tkinter Tic Tac Toe game with an integrated socket-based chat client.
Players can play the game and chat through the GUI without typing into the
terminal window.

## Features

- Custom player names for X and O
- Two game modes:
  - Single Player vs AI
  - Two Players on the same device
- AI difficulty levels:
  - Easy: random moves
  - Medium: tries to win or block
  - Hard: minimax algorithm
- 10-second turn countdown timer
- Score tracking until reset
- Animated game-over banner
- Integrated GUI chat panel

## Chat Features

The chat interface satisfies the GUI chat requirements:

- Message display window
- Text input area
- Send button
- Real-time message updates through a background socket listener
- Clear message formatting for system, local, and peer messages
- Login support
- Peer connection support
- Extra command buttons:
  - Time
  - Who
  - Poem
  - Search Logs

## Run the Chat Server

Start the chat server first:

```bash
python chat_server.py
```

Keep that terminal window open while clients are connected.

## Run the Game Client

In another terminal, start the game:

```bash
python tic_tac_toe.py
```

To test chatting, open the game in two separate terminals:

```bash
python tic_tac_toe.py
python tic_tac_toe.py
```

In each game window:

1. Enter a unique chat name.
2. Keep the default server address, or enter the server IP.
3. Click `Login`.
4. Use `Who` to see online users.
5. Enter a peer name and click `Connect Peer`.
6. Type messages in the input field and click `Send`, or press Enter.

## Project Structure

```text
tic_tac_toe.py      Main Tkinter game and GUI chat client
chat_server.py      Chat server from the provided UP3 scaffold
chat_utils.py       Socket send/receive helpers and chat constants
chat_group.py       Server-side chat group tracking
indexer.py          Search and poem index support
AllSonnets.txt      Poem data for the Poem button
roman.txt.pk        Roman numeral lookup used by poem search
click.mp3           Existing sound asset
win.mp3             Existing sound asset
```
