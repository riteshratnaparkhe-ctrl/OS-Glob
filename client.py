import socket

def main():
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        client.connect(('localhost', 5555))
    except:
        print("Could not connect to the game server.")
        return

    while True:
        try:
            # Receive data from server
            message = client.recv(4096).decode()
            if not message:
                break
            
            # Print whatever the server sent (Board, Wait message, or Turn prompt)
            print(message, end="")
            
            # OS CONCEPT: If the server specifically asks for input, 
            # we enter the blocking 'input' state.
            if "Enter row,col" in message:
                move = input()
                client.send(move.encode())
                
        except Exception as e:
            print("\nConnection closed.")
            break

if __name__ == "__main__":
    main()