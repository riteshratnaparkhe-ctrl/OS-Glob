import socket
import threading

class GameState:
    def __init__(self):
        # Shared Resource: The Game Board
        self.board = [[' ' for _ in range(3)] for _ in range(3)]
        self.current_player = 0  # 0 = X, 1 = O
        self.winner = None
        self.game_over = False
        # OS CONCEPT: Mutex Lock to protect the Critical Section (the board)
        self.lock = threading.Lock()
        
    def check_winner(self):
        # Check rows and columns
        for i in range(3):
            if self.board[i][0] == self.board[i][1] == self.board[i][2] != ' ':
                return self.board[i][0]
            if self.board[0][i] == self.board[1][i] == self.board[2][i] != ' ':
                return self.board[0][i]
        # Check diagonals
        if self.board[0][0] == self.board[1][1] == self.board[2][2] != ' ':
            return self.board[0][0]
        if self.board[0][2] == self.board[1][1] == self.board[2][0] != ' ':
            return self.board[0][2]
        # Check for Draw
        if all(cell != ' ' for row in self.board for cell in row):
            return "Draw"
        return None

    def make_move(self, row, col, player_id):
        # OS CONCEPT: Critical Section Entrance
        with self.lock:
            if self.board[row][col] == ' ' and self.current_player == player_id:
                self.board[row][col] = 'X' if player_id == 0 else 'O'
                self.winner = self.check_winner()
                if self.winner:
                    self.game_over = True
                self.current_player = 1 - self.current_player
                return True
            return False

def handle_client(client_socket, player_id, game_state, turn_sems, clients):
    player_symbol = 'X' if player_id == 0 else 'O'
    try:
        client_socket.send(f"Welcome Player {player_symbol}!\n".encode())
        
        while not game_state.game_over:
            # 1. Inform player of status before blocking
            if game_state.current_player != player_id:
                client_socket.send("Waiting for other player to move...\n".encode())
            
            # OS CONCEPT: Task 3 - Scheduling via Semaphores
            # The thread waits here (Blocked State) until signaled
            turn_sems[player_id].acquire()

            # Check if game ended while this thread was sleeping
            if game_state.game_over:
                break

            client_socket.send(f"\nYOUR TURN ({player_symbol}). Enter row,col (0-2): ".encode())
            
            # OS CONCEPT: Blocking I/O
            data = client_socket.recv(1024).decode().strip()
            if not data: break
            
            try:
                row, col = map(int, data.split(','))
                success = game_state.make_move(row, col, player_id)
                
                if success:
                    # OS CONCEPT: Task 5 - Reader/Writer (Broadcast)
                    # Once writer updates, we broadcast to all readers
                    with game_state.lock:
                        board_str = "\n".join([" | ".join(row) for row in game_state.board])
                    
                    status = f"\nMove by {player_symbol}:\n{board_str}\n"
                    if game_state.winner:
                        status += f"\n*** GAME OVER: {game_state.winner} WINS! ***\n"
                    
                    for c in clients:
                        try:
                            c.send(status.encode())
                        except: pass

                    # Release the OTHER player's semaphore (Round Robin)
                    turn_sems[1 - player_id].release()
                    
                    if game_state.game_over:
                        break
                else:
                    client_socket.send("Invalid move! Try again.\n".encode())
                    turn_sems[player_id].release() # Give turn back to self

            except ValueError:
                client_socket.send("Invalid format. Use row,col (e.g. 0,1)\n".encode())
                turn_sems[player_id].release()

    except Exception as e:
        print(f"Error handling player {player_id}: {e}")
    finally:
        # OS CONCEPT: Resource Deallocation
        # Ensure the other thread isn't stuck if this one crashes
        game_state.game_over = True
        turn_sems[0].release()
        turn_sems[1].release()
        client_socket.close()

def main():
    # OS CONCEPT: Socket Creation
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(('localhost', 5555))
    server.listen(2)
    
    print("OS Lab Game Server Started. Waiting for connections...")
    
    game_state = GameState()
    # OS CONCEPT: Binary Semaphores for Synchronization
    turn_sems = [threading.Semaphore(1), threading.Semaphore(0)]
    clients = []
    
    # OS CONCEPT: Resource Allocation (Max 2 Players)
    for player_id in range(2):
        client_sock, addr = server.accept()
        print(f"Player {player_id} joined from {addr}")
        clients.append(client_sock)
        
        # OS CONCEPT: Multithreading (Task 3)
        # Create a new thread for each 'process' (player)
        thread = threading.Thread(target=handle_client, args=(client_sock, player_id, game_state, turn_sems, clients))
        thread.daemon = True # Kill threads when main server stops
        thread.start()

    # Keep main thread alive
    while not game_state.game_over:
        pass
    print("Game session concluded. Server shutting down.")

if __name__ == "__main__":
    main()