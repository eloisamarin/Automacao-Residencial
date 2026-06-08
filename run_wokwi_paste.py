import pathlib
import sys
import time

import serial


PORT_URL = "rfc2217://localhost:4000"
BAUDRATE = 115200
ROOT = pathlib.Path(__file__).resolve().parent
QUIET_UPLOAD = True


def read_available(ser, delay=0.2):
    time.sleep(delay)
    try:
        if ser.in_waiting:
            text = ser.read(ser.in_waiting).decode("utf-8", "ignore")
            if text:
                print(text, end="")
    except serial.SerialException:
        pass


def paste_exec(ser, code, quiet=False):
    ser.write(b"\x03")
    time.sleep(0.2)
    if ser.in_waiting:
        ser.read(ser.in_waiting)

    ser.write(b"\x05")
    time.sleep(0.2)
    if ser.in_waiting:
        ser.read(ser.in_waiting)

    for line in code.splitlines():
        ser.write(line.encode("utf-8") + b"\r\n")
        time.sleep(0.002)

    ser.write(b"\x04")
    if quiet:
        time.sleep(0.8)
        if ser.in_waiting:
            ser.read(ser.in_waiting)
    else:
        read_available(ser, 0.8)


def write_remote_file(ser, local_name, remote_name):
    content = (ROOT / local_name).read_text(encoding="utf-8")
    chunks = [content[i:i + 900] for i in range(0, len(content), 900)]

    setup = "f = open({!r}, 'w')\nf.close()".format(remote_name)
    paste_exec(ser, setup, quiet=QUIET_UPLOAD)

    total = len(chunks)
    for indice, chunk in enumerate(chunks, start=1):
        code = "f = open({!r}, 'a')\nf.write({!r})\nf.close()".format(remote_name, chunk)
        paste_exec(ser, code, quiet=QUIET_UPLOAD)
        print("  {}: parte {}/{}".format(remote_name, indice, total))

    print("Arquivo enviado:", remote_name)


def run_remote_main(ser):
    code = (
        "try:\n"
        "    exec(open('main.py').read())\n"
        "except Exception as e:\n"
        "    import sys\n"
        "    sys.print_exception(e)\n"
    )
    paste_exec(ser, code)


def main():
    fast = "--fast" in sys.argv
    print("Conectando ao Wokwi em", PORT_URL)
    with serial.serial_for_url(PORT_URL, baudrate=BAUDRATE, timeout=1) as ser:
        time.sleep(1)
        if ser.in_waiting:
            ser.read(ser.in_waiting)

        if not fast:
            print("Enviando driver OLED...")
            write_remote_file(ser, "ssd1306.py", "ssd1306.py")
            print("Enviando programa principal...")
            write_remote_file(ser, "main.py", "main.py")
        else:
            print("Modo rapido: executando main.py ja enviado ao ESP32.")

        print("Executando main.py...")
        run_remote_main(ser)

        while True:
            read_available(ser, 0.5)


if __name__ == "__main__":
    main()
