import tkinter as tk
from tkinter import messagebox, scrolledtext, simpledialog
import json
import queue
import random
import socket
import threading


CHAT_PORT = 1112
SIZE_SPEC = 5


class ChatClientPanel(tk.Frame):
    def __init__(self, root):
        super().__init__(root, bg="#1f2933", padx=12, pady=12)
        self.root = root
        self.socket = None
        self.listener = None
        self.running = False
        self.logged_in = False
        self.chatting = False
        self.name = ""
        self.peer = ""
        self.incoming = queue.Queue()

        self.create_widgets()
        self.poll_incoming()

    def create_widgets(self):
        tk.Label(self, text="Game Chat", font=("Helvetica", 16, "bold"),
                 bg="#1f2933", fg="#f7fafc").grid(row=0, column=0, columnspan=3, sticky="w")

        tk.Label(self, text="Name", bg="#1f2933", fg="#cbd5e0").grid(row=1, column=0, sticky="w", pady=(10, 2))
        self.name_entry = tk.Entry(self, width=14)
        self.name_entry.grid(row=2, column=0, sticky="ew", padx=(0, 6))

        tk.Label(self, text="Server", bg="#1f2933", fg="#cbd5e0").grid(row=1, column=1, sticky="w", pady=(10, 2))
        self.host_entry = tk.Entry(self, width=16)
        self.host_entry.insert(0, socket.gethostbyname(socket.gethostname()))
        self.host_entry.grid(row=2, column=1, sticky="ew", padx=(0, 6))

        self.login_button = tk.Button(self, text="Login", command=self.toggle_login,
                                      bg="#2f855a", fg="white", font=("Helvetica", 10, "bold"))
        self.login_button.grid(row=2, column=2, sticky="ew")

        self.status_label = tk.Label(self, text="Offline", anchor="w", bg="#1f2933", fg="#f6ad55")
        self.status_label.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(6, 8))

        tk.Label(self, text="Peer", bg="#1f2933", fg="#cbd5e0").grid(row=4, column=0, sticky="w")
        self.peer_entry = tk.Entry(self)
        self.peer_entry.grid(row=5, column=0, columnspan=2, sticky="ew", padx=(0, 6))

        self.connect_peer_button = tk.Button(self, text="Connect Peer", command=self.connect_peer,
                                             bg="#3182ce", fg="white")
        self.connect_peer_button.grid(row=5, column=2, sticky="ew")

        self.messages = scrolledtext.ScrolledText(self, width=45, height=20, wrap="word",
                                                  bg="#111827", fg="#e5e7eb", insertbackground="white",
                                                  state="disabled", font=("Consolas", 10))
        self.messages.grid(row=6, column=0, columnspan=3, sticky="nsew", pady=(10, 8))
        self.messages.tag_config("system", foreground="#fbbf24")
        self.messages.tag_config("me", foreground="#93c5fd")
        self.messages.tag_config("peer", foreground="#86efac")
        self.messages.tag_config("error", foreground="#fca5a5")

        self.input_entry = tk.Entry(self, font=("Helvetica", 11))
        self.input_entry.grid(row=7, column=0, columnspan=2, sticky="ew", padx=(0, 6))
        self.input_entry.bind("<Return>", lambda event: self.send_message())

        self.send_button = tk.Button(self, text="Send", command=self.send_message,
                                     bg="#4a5568", fg="white", font=("Helvetica", 10, "bold"))
        self.send_button.grid(row=7, column=2, sticky="ew")

        self.time_button = tk.Button(self, text="Time", command=lambda: self.request_server_action({"action": "time"}))
        self.time_button.grid(row=8, column=0, sticky="ew", pady=(8, 0), padx=(0, 4))

        self.who_button = tk.Button(self, text="Who", command=lambda: self.request_server_action({"action": "list"}))
        self.who_button.grid(row=8, column=1, sticky="ew", pady=(8, 0), padx=4)

        self.poem_button = tk.Button(self, text="Poem", command=self.request_poem)
        self.poem_button.grid(row=8, column=2, sticky="ew", pady=(8, 0), padx=(4, 0))

        self.search_button = tk.Button(self, text="Search Logs", command=self.request_search)
        self.search_button.grid(row=9, column=0, columnspan=2, sticky="ew", pady=(6, 0), padx=(0, 6))

        self.disconnect_button = tk.Button(self, text="Leave Chat", command=self.leave_chat,
                                           bg="#744210", fg="white")
        self.disconnect_button.grid(row=9, column=2, sticky="ew", pady=(6, 0))

        for col in range(3):
            self.grid_columnconfigure(col, weight=1)
        self.grid_rowconfigure(6, weight=1)

        self.add_message("System", "Start chat_server.py, enter a name, then log in.", "system")

    def toggle_login(self):
        if self.logged_in or self.running:
            self.close()
            self.add_message("System", "Disconnected from chat server.", "system")
            return
        self.login()

    def login(self):
        name = self.name_entry.get().strip()
        host = self.host_entry.get().strip()
        if not name or not host:
            messagebox.showwarning("Chat Login", "Enter both a name and a server address.")
            return

        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(4)
            self.socket.connect((host, CHAT_PORT))
            self.socket.settimeout(None)
        except OSError as exc:
            self.close_socket()
            self.add_message("Error", f"Could not connect to {host}:{CHAT_PORT} ({exc})", "error")
            return

        self.name = name
        self.running = True
        self.listener = threading.Thread(target=self.recv_loop, daemon=True)
        self.listener.start()
        self.send_json({"action": "login", "name": name})
        self.status_label.config(text="Logging in...", fg="#f6ad55")

    def recv_loop(self):
        while self.running:
            try:
                raw = self.recv_raw()
                if not raw:
                    break
                self.incoming.put(("message", raw))
            except socket.timeout:
                continue
            except OSError as exc:
                if self.running:
                    self.incoming.put(("error", str(exc)))
                break
        if self.running:
            self.incoming.put(("closed", "Connection closed by server."))

    def recv_raw(self):
        size_text = self.recv_exact(SIZE_SPEC)
        if not size_text:
            return ""
        return self.recv_exact(int(size_text))

    def recv_exact(self, size):
        chunks = []
        received = 0
        while received < size and self.running:
            chunk = self.socket.recv(size - received)
            if not chunk:
                return ""
            chunks.append(chunk.decode())
            received += len(chunk)
        return "".join(chunks)

    def send_json(self, payload):
        if not self.socket:
            return False
        try:
            msg = json.dumps(payload)
            packet = (("0" * SIZE_SPEC + str(len(msg)))[-SIZE_SPEC:] + msg).encode()
            self.socket.sendall(packet)
            return True
        except OSError as exc:
            self.add_message("Error", f"Send failed: {exc}", "error")
            self.close_socket()
            self.set_logged_out()
            return False

    def poll_incoming(self):
        while not self.incoming.empty():
            kind, payload = self.incoming.get()
            if kind == "message":
                self.handle_server_message(payload)
            elif kind == "error":
                self.add_message("Error", payload, "error")
            elif kind == "closed":
                self.add_message("System", payload, "system")
                self.close_socket()
                self.set_logged_out()
        self.root.after(100, self.poll_incoming)

    def handle_server_message(self, raw):
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            self.add_message("Server", raw, "system")
            return

        action = msg.get("action")
        if action == "login":
            if msg.get("status") == "ok":
                self.logged_in = True
                self.name_entry.config(state="disabled")
                self.host_entry.config(state="disabled")
                self.login_button.config(text="Logout", bg="#9b2c2c")
                self.status_label.config(text=f"Logged in as {self.name}", fg="#9ae6b4")
                self.add_message("System", f"Welcome, {self.name}. Use Who, Time, Poem, Search, or connect to a peer.", "system")
            elif msg.get("status") == "duplicate":
                self.add_message("Error", "That username is already logged in. Try another name.", "error")
                self.close()
        elif action == "connect":
            self.handle_connect_response(msg)
        elif action == "exchange":
            sender = msg.get("from", "[Peer]").strip()
            self.add_message(sender, msg.get("message", ""), "peer")
        elif action == "disconnect":
            self.chatting = False
            self.peer = ""
            self.status_label.config(text=f"Logged in as {self.name}", fg="#9ae6b4")
            self.add_message("System", msg.get("msg", "You left the chat."), "system")
        elif action == "list":
            self.add_message("Who", msg.get("results", ""), "system")
        elif action == "time":
            self.add_message("Time", msg.get("results", ""), "system")
        elif action == "poem":
            self.add_message("Poem", msg.get("results", ""), "system")
        elif action == "search":
            self.add_message("Search", msg.get("results", ""), "system")

    def handle_connect_response(self, msg):
        status = msg.get("status")
        if status == "success":
            self.chatting = True
            self.peer = self.peer_entry.get().strip()
            self.status_label.config(text=f"Chatting with {self.peer}", fg="#90cdf4")
            self.add_message("System", f"Connected with {self.peer}. Chat away.", "system")
        elif status == "request":
            self.chatting = True
            self.peer = msg.get("from", "")
            self.peer_entry.delete(0, tk.END)
            self.peer_entry.insert(0, self.peer)
            self.status_label.config(text=f"Chatting with {self.peer}", fg="#90cdf4")
            self.add_message("System", f"{self.peer} connected with you. Chat away.", "system")
        elif status == "self":
            self.add_message("System", "You cannot connect to yourself.", "system")
        elif status == "no-user":
            self.add_message("System", "That user is not online.", "system")
        else:
            self.add_message("System", "Connection unsuccessful.", "system")

    def connect_peer(self):
        peer = self.peer_entry.get().strip()
        if not self.ensure_logged_in() or not peer:
            return
        self.send_json({"action": "connect", "target": peer})

    def send_message(self):
        text = self.input_entry.get().strip()
        if not text:
            return
        self.input_entry.delete(0, tk.END)

        if not self.ensure_logged_in():
            return

        if not self.chatting:
            if text.startswith("c "):
                self.peer_entry.delete(0, tk.END)
                self.peer_entry.insert(0, text[2:].strip())
                self.connect_peer()
            elif text == "time":
                self.request_server_action({"action": "time"})
            elif text == "who":
                self.request_server_action({"action": "list"})
            elif text.startswith("?"):
                self.request_server_action({"action": "search", "target": text[1:].strip()})
            elif text.startswith("p") and text[1:].strip().isdigit():
                self.request_server_action({"action": "poem", "target": text[1:].strip()})
            else:
                self.add_message("System", "Connect to a peer before sending chat messages.", "system")
            return

        self.add_message("Me", text, "me")
        self.send_json({"action": "exchange", "from": f"[{self.name}]", "message": text})
        if text.lower() == "bye":
            self.leave_chat()

    def request_server_action(self, payload):
        if self.ensure_logged_in():
            self.send_json(payload)

    def request_poem(self):
        if not self.ensure_logged_in():
            return
        poem_number = simpledialog.askstring("Poem", "Enter a sonnet number:")
        if poem_number and poem_number.strip().isdigit():
            self.send_json({"action": "poem", "target": poem_number.strip()})

    def request_search(self):
        if not self.ensure_logged_in():
            return
        term = simpledialog.askstring("Search Logs", "Enter a search term:")
        if term:
            self.send_json({"action": "search", "target": term.strip()})

    def leave_chat(self):
        if self.logged_in and self.chatting:
            self.send_json({"action": "disconnect"})
            self.chatting = False
            self.peer = ""
            self.status_label.config(text=f"Logged in as {self.name}", fg="#9ae6b4")
            self.add_message("System", "You left the current chat.", "system")

    def ensure_logged_in(self):
        if not self.logged_in:
            self.add_message("System", "Log in to the chat server first.", "system")
            return False
        return True

    def add_message(self, sender, text, tag):
        self.messages.config(state="normal")
        self.messages.insert(tk.END, f"{sender}: {text}\n\n", tag)
        self.messages.see(tk.END)
        self.messages.config(state="disabled")

    def set_logged_out(self):
        self.logged_in = False
        self.chatting = False
        self.peer = ""
        self.status_label.config(text="Offline", fg="#f6ad55")
        self.login_button.config(text="Login", bg="#2f855a")
        self.name_entry.config(state="normal")
        self.host_entry.config(state="normal")

    def close_socket(self):
        self.running = False
        if self.socket:
            try:
                self.socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                self.socket.close()
            except OSError:
                pass
            self.socket = None

    def close(self):
        if self.logged_in and self.chatting:
            self.send_json({"action": "disconnect"})
        self.close_socket()
        self.set_logged_out()

class TicTacToe:
    def __init__(self, root):
        self.root = root
        self.root.title("Tic Tac Toe - InternPe Project")
        self.root.configure(bg="#222222")
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.game_mode = tk.StringVar(value="Two Players")
        self.difficulty = "Easy"
        self.player_names = {"X": "X", "O": "O"}
        self.current_player = "X"
        self.board = [["" for _ in range(3)] for _ in range(3)]
        self.score = {"X": 0, "O": 0}
        self.buttons = [[None for _ in range(3)] for _ in range(3)]
        self.timer_seconds = 10
        self.remaining_time = 10
        self.timer_id = None
        self.started = False

        self.create_ui()

    def create_ui(self):
        menu = tk.OptionMenu(self.root, self.game_mode, "Two Players", "Single Player", command=self.on_mode_change)
        menu.config(font=("Helvetica", 12), bg="#dddddd")
        menu.grid(row=0, column=1, pady=(10, 0))

        self.x_frame = tk.Frame(self.root, bg="#222222")
        self.x_frame.grid(row=0, column=0, sticky="w", padx=10, pady=(10, 0))
        tk.Label(self.x_frame, text="👤", bg="#222222", fg="white").pack(side="left")
        self.name_x_btn = tk.Button(self.x_frame, text="X", font=("Helvetica", 12, "bold"),
                                    bg="#444444", fg="white", command=lambda: self.set_name("X"))
        self.name_x_btn.pack(side="left")

        self.o_frame = tk.Frame(self.root, bg="#222222")
        self.o_frame.grid(row=0, column=2, sticky="e", padx=10, pady=(10, 0))
        self.name_o_btn = tk.Button(self.o_frame, text="O", font=("Helvetica", 12, "bold"),
                                    bg="#444444", fg="white", command=lambda: self.set_name("O"))
        self.name_o_btn.pack(side="left")
        tk.Label(self.o_frame, text="👤", bg="#222222", fg="white").pack(side="left")

        self.score_label = tk.Label(self.root, text="", font=("Helvetica", 16, "bold"), fg="#00ffcc", bg="#222222")
        self.score_label.grid(row=1, column=0, columnspan=3, pady=(10, 0))

        self.timer_label = tk.Label(self.root, text="", font=("Helvetica", 14), fg="yellow", bg="#222222")
        self.timer_label.grid(row=2, column=0, columnspan=3, pady=(0, 10))

        for i in range(3):
            for j in range(3):
                btn = tk.Button(self.root, text="", font=("Helvetica", 32, "bold"), width=5, height=2,
                                bg="#333333", fg="#ffffff", activebackground="#00cc99",
                                command=lambda row=i, col=j: self.on_click(row, col))
                btn.grid(row=i + 3, column=j, padx=5, pady=5)
                self.buttons[i][j] = btn

        self.restart_button = tk.Button(self.root, text="🔁 Restart Game", font=("Helvetica", 12),
                                        bg="#444444", fg="white", command=self.reset_board)
        self.restart_button.grid(row=6, column=0, pady=15)

        self.close_button = tk.Button(self.root, text="🚪 Close Game", font=("Helvetica", 12),
                                      bg="#999999", fg="white", command=self.on_close)
        self.close_button.grid(row=6, column=1, pady=15)

        self.reset_score_button = tk.Button(self.root, text="🔄 Reset Score", font=("Helvetica", 12),
                                            bg="#cc4444", fg="white", command=self.reset_game)
        self.reset_score_button.grid(row=6, column=2, pady=15)

        self.start_btn = tk.Button(self.root, text="✅ Start Game", font=("Helvetica", 12),
                                   bg="#00aa00", fg="white", command=self.start_game)
        self.start_btn.grid(row=7, column=1, pady=(5, 15))

        self.banner_frame = tk.Frame(self.root, bg="#333333", height=30)
        self.banner_frame.grid(row=8, column=0, columnspan=3, sticky="nsew")
        self.banner_frame.grid_propagate(False)
        self.banner_label = tk.Label(self.banner_frame, text="", font=("Helvetica", 20, "bold"),
                                     bg="#333333", fg="white", justify="center")
        self.banner_label.pack(expand=True)

        self.chat_panel = ChatClientPanel(self.root)
        self.chat_panel.grid(row=0, column=3, rowspan=9, sticky="nsew", padx=(16, 10), pady=10)
        self.root.grid_columnconfigure(3, weight=1)
        self.root.grid_rowconfigure(6, weight=1)

    def on_mode_change(self, value):
        if value == "Single Player":
            level = simpledialog.askstring("Choose Difficulty", "Select AI difficulty (Easy / Medium / Hard):")
            if level in ["Easy", "Medium", "Hard"]:
                self.difficulty = level
            else:
                self.difficulty = "Easy"

    def set_name(self, player):
        new_name = simpledialog.askstring("Enter Name", f"Enter name for Player {player}:")
        if new_name:
            self.player_names[player] = new_name
            (self.name_x_btn if player == "X" else self.name_o_btn).config(text=new_name)
            self.update_score()

    def start_game(self):
        self.started = True
        self.update_score()
        self.reset_board()
        self.start_timer()

    def on_click(self, row, col):
        if not self.started or self.buttons[row][col]["text"] != "":
            return
        self.stop_timer()
        self.make_move(row, col, self.current_player)
        if self.check_game_over(): return
        self.switch_player()
        if self.game_mode.get() == "Single Player" and self.current_player == "O":
            self.root.after(500, self.ai_move)
        else:
            self.start_timer()

    def make_move(self, row, col, player):
        self.buttons[row][col]["text"] = player
        self.board[row][col] = player

    def switch_player(self):
        self.current_player = "O" if self.current_player == "X" else "X"
        self.update_score()

    def ai_move(self):
        row, col = self.get_ai_move()
        self.make_move(row, col, "O")
        if not self.check_game_over():
            self.switch_player()
            self.start_timer()

    def get_ai_move(self):
        empty = [(i, j) for i in range(3) for j in range(3) if self.board[i][j] == ""]
        if self.difficulty == "Easy":
            return random.choice(empty)
        elif self.difficulty == "Medium":
            for i, j in empty:
                self.board[i][j] = "O"
                if self.check_win("O"):
                    self.board[i][j] = ""
                    return i, j
                self.board[i][j] = ""
            for i, j in empty:
                self.board[i][j] = "X"
                if self.check_win("X"):
                    self.board[i][j] = ""
                    return i, j
                self.board[i][j] = ""
            return random.choice(empty)
        else:
            return self.minimax(True)[1]

    def minimax(self, is_maximizing):
        winner = self.check_winner()
        if winner == "O": return 1, None
        if winner == "X": return -1, None
        if self.is_draw(): return 0, None

        best = (-float("inf"), None) if is_maximizing else (float("inf"), None)
        for i in range(3):
            for j in range(3):
                if self.board[i][j] == "":
                    self.board[i][j] = "O" if is_maximizing else "X"
                    score, _ = self.minimax(not is_maximizing)
                    self.board[i][j] = ""
                    if (is_maximizing and score > best[0]) or (not is_maximizing and score < best[0]):
                        best = (score, (i, j))
        return best

    def check_game_over(self):
        if self.check_win(self.current_player):
            self.score[self.current_player] += 1
            self.update_score()
            self.show_banner(f"🎯 GAME OVER - {self.player_names[self.current_player]} Wins!", "green")
            self.stop_timer()
            self.disable_board()
            return True
        elif self.is_draw():
            self.show_banner("🎯 GAME OVER - It's a Draw!", "yellow")
            self.stop_timer()
            self.disable_board()
            return True
        return False

    def highlight_cells(self, cells):
        for i, j in cells:
            self.buttons[i][j].config(bg="#00ff99")

    def check_win(self, player):
        for i in range(3):
            if all(self.board[i][j] == player for j in range(3)):
                self.highlight_cells([(i, j) for j in range(3)])
                return True
        for j in range(3):
            if all(self.board[i][j] == player for i in range(3)):
                self.highlight_cells([(i, j) for i in range(3)])
                return True
        if all(self.board[i][i] == player for i in range(3)):
            self.highlight_cells([(i, i) for i in range(3)])
            return True
        if all(self.board[i][2 - i] == player for i in range(3)):
            self.highlight_cells([(i, 2 - i) for i in range(3)])
            return True
        return False

    def check_winner(self):
        for player in ["X", "O"]:
            if self.check_win(player): return player
        return None

    def is_draw(self):
        return all(self.board[i][j] != "" for i in range(3) for j in range(3))

    def reset_board(self):
        for i in range(3):
            for j in range(3):
                self.buttons[i][j]["text"] = ""
                self.buttons[i][j]["bg"] = "#333333"
                self.buttons[i][j]["state"] = "normal"
                self.board[i][j] = ""
        self.current_player = "X"
        self.stop_timer()

    def reset_game(self):
        self.reset_board()
        self.score = {"X": 0, "O": 0}
        self.update_score()
        self.banner_label.config(text="")
        self.banner_frame.config(height=30)
        self.started = False

    def update_score(self):
        self.score_label.config(
            text=f"🏆 Score - {self.player_names['X']}: {self.score['X']} | {self.player_names['O']}: {self.score['O']}"
        )

    def disable_board(self):
        for i in range(3):
            for j in range(3):
                self.buttons[i][j]["state"] = "disabled"

    def show_banner(self, message, color):
        self.banner_label.config(text=message, fg=color)
        self.expand_banner(height=30, target=100)
        self.root.after(7000, lambda: self.shrink_banner(height=100, target=30))

    def expand_banner(self, height, target):
        if height <= target:
            self.banner_frame.config(height=height)
            self.root.after(10, lambda: self.expand_banner(height + 5, target))

    def shrink_banner(self, height, target):
        if height >= target:
            self.banner_frame.config(height=height)
            self.root.after(10, lambda: self.shrink_banner(height - 5, target))
        else:
            self.banner_frame.config(height=target)
            self.banner_label.config(text="")
            self.reset_board()

    def start_timer(self):
        self.remaining_time = self.timer_seconds
        self.update_timer_display()
        self.run_timer()

    def run_timer(self):
        if self.remaining_time > 0:
            self.remaining_time -= 1
            self.update_timer_display()
            self.timer_id = self.root.after(1000, self.run_timer)
        else:
            self.timer_label.config(text="⏰ Time's up!")
            self.switch_player()
            if self.game_mode.get() == "Single Player" and self.current_player == "O":
                self.root.after(500, self.ai_move)
            else:
                self.start_timer()

    def stop_timer(self):
        if self.timer_id:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None

    def update_timer_display(self):
        self.timer_label.config(
            text=f"⏳ {self.player_names[self.current_player]}'s Turn - {self.remaining_time}s left"
        )

    def on_close(self):
        if hasattr(self, "chat_panel"):
            self.chat_panel.close()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    game = TicTacToe(root)
    root.mainloop()
