# client.py

import socket
import sys
import hashlib
import getpass
import os
import time
import predict

HOST = "127.0.0.1"
PORT = 5001

# function

def connect():
    # TODO (group 2) creates the socket and connects to the server. 
    # prints a clear error if the server can't be reached.

    #Creates socket, Host and Port
    soc = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    #trys to connect to server, if it fails it will print an error and exit
    try:
        soc.connect((HOST, PORT))

    except OSError:
        print("Connection Error")
        sys.exit()

    #socket is returned
    return soc

def login(soc):
    # TODO (group 3) akss for the username and password, sends 
    # LOGIN without a clear-text password, and reports OK or ERR
    print("Please enter your username and password.")
    username = "_".join(input("Username: ").split())
    password = getpass.getpass("Password: ")

    if not username or not password or " " in username:
        print("Username and password are required, and username cannot contain spaces.")
        return False

    try:
        soc.send(f'LOGIN {username}\n'.encode())
        reply = soc.recv(1024).decode().strip().split()


        if len(reply) != 2 or reply[0] != "OK":
            print("Wrong username or password")
            return False

        salt = bytes.fromhex(reply[1])
        key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200000).hex()
        soc.send(f'PASS {key}\n'.encode())

        reply = soc.recv(1024).decode().strip()
    except (ConnectionError, OSError):
        print("Login Failed: Lost Connection")
        return False

    if reply == "OK":
        print("Logged in.")
        return True

    print("Login Failed: Wrong username or password")
    return False
    

def read_line(soc):
    #reads one byte at a time up to the newline so data is never missed
    line = b""
    while True:
        byte = soc.recv(1)
        if byte == b"":
            return None
        if byte == b"\n":
            return line.decode().strip()
        line = line + byte

def do_dir(soc):
    # TODO (group 2) sends DIR, reads the size, reads that many bytes, and
    # prints the listing
    
    #sends request to server
    try:
        soc.send(b'DIR\n')

    except OSError:
        print("Error: Lost connection to server")
        return

    #reads the expected size and listing from server
    try:
        part1 = read_line(soc)
    except OSError:
        print("Error: Lost connection to server")
        return

    if part1 is None:
        print("Error: Lost connection to server")
        return

    part2 = part1.split()

    if len(part2) < 2 or part2[0] != "OK":
        print(f"Error: server responded with {part1}")
        return
    
    expectedsize = int(part2[1])
    listing = b''

    #if the listing is larger than 1024 bytes, it will keep receiving until it matches the expected size
    try:
        while len(listing) < expectedsize:
            moreListing = soc.recv(1024)

            #if the server sends no more data, it will break the loop
            if not moreListing:
                break

            listing += moreListing
    except (ConnectionResetError, BrokenPipeError, OSError):
        print("Error: Lost connection to server during directory listing.")
        return


    #checks if the received sizes matches the expected size, if it does not match it will print an error message
    if(len(listing) != expectedsize):
        print("Error: received size does not match expected size.")

    #prints the listing
    print(listing.decode())
    
        
        
        
        


def do_upload(soc, argument):
    filename = argument

    if not os.path.isfile(filename):
        print(f"Error: local file '{filename}' not found.")
        return False, 0.0, 0

    # send upload request and filename and size to server
    size = os.path.getsize(filename)
    message = f'UPLOAD {filename} {size}\n'.encode()

    try:
        soc.send(message)
    except OSError:
        print("Error: Lost connection to server")
        return False, 0.0, 0

    # response from server
    try:
        response = soc.recv(1024).decode().strip()
    except OSError:
        print("Error: lost connection to server")
        return False, 0.0, 0

    # if response is EXISTS, ask user if they want to overwrite the file
    if response == "EXISTS":
        answer = input(f"{filename} already exists on the server. Do you want to overwrite it? (yes/no): ")
        if answer.lower() != "yes":
            soc.send(b'NO\n')
            soc.recv(1024)
            print("Upload cancelled.")
            return False, 0.0, 0
        else:
            try:
                soc.send(b'YES\n')
            except OSError:
                print("Error: lost connection to server")
                return False, 0.0, 0

    # if neither OK or EXISTS, then it will print an error message
    elif response != "OK" and response != "EXISTS":
        print(f"Error: server responded with {response}")
        return False, 0.0, 0

    # opens file and sends it to the server
    currentupload = 0
    totalsize = os.path.getsize(filename)

    start = time.perf_counter()
    try:
        with open(filename, 'rb') as file:
            while True:
                section = file.read(1024)
                if not section:
                    break
                soc.send(section)

                currentupload += len(section)
                print(f"Transferred {currentupload} / {totalsize} bytes", end='\r')

    except (ConnectionResetError, BrokenPipeError, OSError):
        print("Error: Lost connection to server during file upload.")
        return False, 0.0, 0

    # response from server after upload
    try:
        final_response = soc.recv(1024).decode().strip()
    except OSError:
        print("Error: lost connection to server")
        return False, 0.0, 0

    elapsed = time.perf_counter() - start

    if final_response == "OK":
        rate = (totalsize / (1024 * 1024)) / elapsed if elapsed > 0 else 0.0
        print(f"\n{filename} uploaded successfully ({totalsize / (1024 * 1024):.2f} MiB in {elapsed:.3f} s, {rate:.2f} MiB/s).")
        return True, elapsed, totalsize
    else:
        print(f"Error: server responded with {final_response}")
        return False, elapsed, totalsize


    

def do_download(soc, argument):
    filename = argument

    # sends a download request to the server
    try:
        soc.send(f'DOWNLOAD {filename}\n'.encode())
    except OSError:
        print("Error: lost connection to server")
        return False, 0.0, 0

    # reads the expected size and response from server
    try:
        part1 = read_line(soc)
    except OSError:
        print("Error: lost connection to server")
        return False, 0.0, 0

    if part1 is None:
        print("Error: Lost connection to server")
        return False, 0.0, 0

    part2 = part1.split()

    if len(part2) < 2 or part2[0] != "OK":
        print(f"Error: server responded with {part1}")
        return False, 0.0, 0

    expectedsize = int(part2[1])
    receivedsize = 0

    start = time.perf_counter()
    try:
        with open(filename, 'wb') as file:
            while receivedsize < expectedsize:
                data = soc.recv(1024)
                if not data:
                    break

                file.write(data)
                receivedsize += len(data)
                print(f"Received {receivedsize} / {expectedsize} bytes", end='\r')

    except (ConnectionResetError, BrokenPipeError, OSError):
        print("Error: Lost connection to server during file download.")
        return False, 0.0, 0

    elapsed = time.perf_counter() - start

    if receivedsize != expectedsize:
        print("Error: received size does not match expected size.")
        return False, elapsed, receivedsize
    else:
        rate = (expectedsize / (1024 * 1024)) / elapsed if elapsed > 0 else 0.0
        print(f"\n{filename} downloaded successfully ({expectedsize / (1024 * 1024):.2f} MiB in {elapsed:.3f} s, {rate:.2f} MiB/s).")
        return True, elapsed, expectedsize



def do_delete(soc, argument):
    # TODO (group 2) sends DELETE and prints the server's reply

    #saves the argument as filenmae
    filename = argument

    #sends delete request to server
    try:
        soc.send(f'DELETE {filename}\n'.encode())
    except OSError:
        print("Error: lost connection to server")
        return

    #listens for a response and prints it
    try:
        response = soc.recv(1024).decode().strip()
    except OSError:
        print("Error: lost connection to server")
        return
    
    print(f"Server response: {response}")


def do_subfolder(soc, argument):
    # TODO (group 2) sends SUBFOLDER create or delete with the path
    # and prints the reply

    #Check if the argument is 2 parts
    if len(argument.split()) !=2:
        print("ERR: Subfolder command needs two arguments: foldername and action (create or delete)")
        return

    #Makes subfolder request
    try:
        soc.send(f'SUBFOLDER {argument}\n'.encode()) #remember argument needs to be split on server side, sents as foldername and action (create or delete)
    except OSError:
        print("Error: lost connection to server")
        return

    #listens for a response and prints it
    try:
        response = soc.recv(1024).decode().strip()
    except OSError:
        print("Error: lost connection to server")
        return
    
    print(f'Server response: {response}')



def predict_transfer_time(soc, argument):
    # Usage: PREDICT <upload|download> <filename> [active_clients]
    parts = argument.split()
    if len(parts) not in (2, 3):
        print("Usage: PREDICT <upload|download> <filename> [active_clients]")
        return

    direction = parts[0].lower()
    filename = parts[1]
    if direction not in ("upload", "download"):
        print("Error: direction must be 'upload' or 'download'.")
        return
    if " " in filename:
        print("Error: file names cannot contain spaces.")
        return

    try:
        active_clients = int(parts[2]) if len(parts) == 3 else 1
    except ValueError:
        print("Error: active_clients must be an integer.")
        return

    if direction == "upload":
        if not os.path.isfile(filename):
            print(f"Error: local file '{filename}' not found.")
            return
        size_bytes = os.path.getsize(filename)
    else:
        size_input = input("Estimated file size in MiB (or press Enter if local copy exists): ").strip()
        if size_input:
            try:
                size_bytes = int(float(size_input) * 1024 * 1024)
            except ValueError:
                print("Error: invalid size.")
                return
        elif os.path.isfile(filename):
            size_bytes = os.path.getsize(filename)
        else:
            print("Error: specify size in MiB when file is not present locally.")
            return

    print(f"Requesting LLM prediction for {direction} of {filename} ({size_bytes / (1024 * 1024):.2f} MiB)...")
    try:
        result = predict.get_prediction(
            direction=direction,
            filename=filename,
            size_bytes=size_bytes,
            host=HOST,
            active_clients=active_clients,
        )
    except Exception as exc:
        print(f"LLM Prediction Error: {exc}")
        return

    pred_sec = result["predicted_seconds"]
    pred_rate = result["predicted_rate_mbs"]
    print(f"LLM Predicted Time : {pred_sec:.3f} s ({pred_rate:.2f} MiB/s)")
    if result["reasoning"]:
        print(f"LLM Reasoning      : {result['reasoning']}")

    run_now = input("Run transfer now to compare measured vs. predicted? (yes/no): ").strip().lower()
    if run_now != "yes":
        return

    start = time.perf_counter()
    if direction == "upload":
        do_upload(soc, filename)
    else:
        do_download(soc, filename)
    actual_sec = time.perf_counter() - start
    actual_rate = (size_bytes / (1024 * 1024)) / actual_sec if actual_sec > 0 else 0.0
    error_pct = abs(actual_sec - pred_sec) / actual_sec * 100 if actual_sec > 0 else 0.0

    print("\n--- Prediction vs. Measured Comparison ---")
    print(f"File             : {filename} ({size_bytes / (1024 * 1024):.2f} MiB)")
    print(f"Predicted Time   : {pred_sec:.3f} s ({pred_rate:.2f} MiB/s)")
    print(f"Measured Time    : {actual_sec:.3f} s ({actual_rate:.2f} MiB/s)")
    print(f"Absolute Error   : {abs(actual_sec - pred_sec):.3f} s ({error_pct:.1f}%)")
    print("------------------------------------------")


def main():
    # TODO (group 2) the input loop: reads what the user types, splits it into a
    # command and arguments, calls the right function, and stops on QUIT

    #connect to server
    soc = connect()

    for attempt in range(3):
        if login(soc):
            break
    else:
        print(f"Too many failed attempts. Exiting.")
        soc.close()
        sys.exit()

    #ask for command
    print("Please enter a command (DIR, UPLOAD, DOWNLOAD, DELETE, SUBFOLDER, PREDICT, QUIT):")



    #while loop that asks for commands until the user quits
    while True:
        message = input(" -> ")

        #splits the message into command and argument
        parts = message.split(maxsplit=1)

        if not parts:
            print("No command entered. Please try again.")
            continue

        command = parts[0].upper()

        argument = parts[1] if len(parts) > 1 else ""


        #checks if any of the commands match, if they do it will call that function, otherwise it will print an error message
        if command == "QUIT":
            break

        #before other commands, it will check if argument contains spaces
        if argument and command in ["UPLOAD", "DOWNLOAD", "DELETE"]:    
            if ' ' in argument:
                print("Error: file names cannot contain spaces.")
                continue

        if command == "DIR":
            do_dir(soc)

        elif command == "UPLOAD":
            do_upload(soc, argument)

        elif command  == "DOWNLOAD":
            do_download(soc, argument)

        elif command == "DELETE":
            do_delete(soc, argument)

        elif command == "SUBFOLDER":
            do_subfolder(soc,argument)

        elif command == "PREDICT":
            predict_transfer_time(soc, argument)

        else:
            print("Invalid command. Please try again.")

    #closes connection to server
    try:
        soc.send(b'QUIT\n')
    except OSError:
        print("Error: lost connection to server")
    
    soc.close()


if __name__=="__main__":
    main()
