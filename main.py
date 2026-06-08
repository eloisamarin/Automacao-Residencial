import machine
import time
import dht
import ssd1306
import network
import ujson
import socket
import gc
from umqtt.simple import MQTTClient

# ==========================================
# 1. CONFIGURACAO MQTT / WIFI
# ==========================================

WIFI_SSID = "Wokwi-GUEST"
WIFI_PASSWORD = ""

# Para a simulacao no Wokwi, use o broker publico sem TLS.
# HiveMQ Cloud usa porta 8883 com TLS/SSL e usuario/senha obrigatorios.
MQTT_BROKER = "broker.hivemq.com"
MQTT_PORT = 1883
MQTT_SSL = False
# Credenciais MQTT (deixe vazias para brokers que nao exigem autenticacao)
MQTT_USER = ""
MQTT_PASSWORD = ""

CLIENT_ID = "esp32-eloisa-" + "".join("{:02x}".format(b) for b in machine.unique_id())
TOPIC_BASE = "casa/eloisa/" + CLIENT_ID
TOPIC_SENSORES = TOPIC_BASE + "/sensores"
TOPIC_SENSORES_GERAL = "casa/eloisa/sensores"
TOPIC_STATUS = TOPIC_BASE + "/status"
TOPIC_COMANDOS = TOPIC_BASE + "/comandos"
TOPIC_COMANDOS_GERAL = "casa/eloisa/comandos"
TOPIC_COMANDOS_ATUADORES = "casa/eloisa/comandos/#"

INTERVALO_PUBLICACAO_MS = 3000
INTERVALO_ALERTA_MS = 60000
INTERVALO_REGISTRO_SHEETS_MS = 7200000  # 2 horas
servo_graus = 90
mqtt = None
ultimo_alerta = 0
ultimo_registro_sheets = 0
web_server = None

# ==========================================
# 2. CONFIGURACAO GOOGLE SHEETS / ALERTAS
# ==========================================

#  URL do Google Apps Script publicado como App da Web.
GOOGLE_SCRIPT_URL = "https://script.google.com/macros/s/AKfycbwmDdqllYkipJ6RaSe5tzV2JTlxyynH-kXtTMp6NW2jovmXd9iMtJIKztbWvi-oXxIiNA/exec"
ENVIAR_GOOGLE_DIRETO = True

LIMITE_TEMPERATURA = 40
LIMITE_GAS = 3000
LIMITE_AGUA_CM = 30

# ==========================================
# 2. CONFIGURACAO E INICIALIZACAO DOS PINOS
# ==========================================

# --- Display OLED (Comunicacao I2C) ---
i2c = machine.I2C(0, scl=machine.Pin(22), sda=machine.Pin(21))
oled = ssd1306.SSD1306_I2C(128, 64, i2c)

# --- Sensores ---
sensor_dht = dht.DHT22(machine.Pin(15))
pir = machine.Pin(13, machine.Pin.IN)
ldr = machine.ADC(machine.Pin(34))
ldr.atten(machine.ADC.ATTN_11DB)
sensor_gas = machine.ADC(machine.Pin(35))
sensor_gas.atten(machine.ADC.ATTN_11DB)
trig = machine.Pin(5, machine.Pin.OUT)
echo = machine.Pin(18, machine.Pin.IN)

# --- Atuadores ---
led_sala = machine.Pin(2, machine.Pin.OUT)
led_quintal = machine.Pin(4, machine.Pin.OUT)
buzzer = machine.Pin(14, machine.Pin.OUT)
rele_bomba = machine.Pin(27, machine.Pin.OUT)
servo_pin = machine.Pin(12)
servo = machine.PWM(servo_pin, freq=50)

# ==========================================
# 3. FUNCOES AUXILIARES
# ==========================================

def mostrar_oled(linha1, linha2="", linha3="", linha4="", linha5="", linha6=""):
    oled.fill(0)
    oled.text(str(linha1)[:21], 0, 0, 1)
    oled.text(str(linha2)[:21], 0, 8, 1)
    oled.text(str(linha3)[:21], 0, 16, 1)
    oled.text(str(linha4)[:21], 0, 24, 1)
    oled.text(str(linha5)[:21], 0, 32, 1)
    oled.text(str(linha6)[:21], 0, 40, 1)
    oled.show()


def conectar_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)

    if not wlan.isconnected():
        print("Conectando ao Wi-Fi...")
        mostrar_oled("Conectando", "Wi-Fi...")
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)

        while not wlan.isconnected():
            time.sleep(0.5)
            print(".", end="")

    print("\nWi-Fi conectado:", wlan.ifconfig())
    mostrar_oled("Wi-Fi OK", wlan.ifconfig()[0])
    return wlan


def ajustar_servo(graus):
    global servo_graus
    graus = max(0, min(180, int(graus)))
    duty = int(26 + (graus / 180) * 102)
    servo.duty(duty)
    servo_graus = graus


def aplicar_comandos(comandos):
    if "led_sala" in comandos:
        led_sala.value(1 if comandos["led_sala"] else 0)

    if "led_quintal" in comandos:
        led_quintal.value(1 if comandos["led_quintal"] else 0)

    if "buzzer" in comandos:
        buzzer.value(1 if comandos["buzzer"] else 0)

    if "bomba" in comandos:
        rele_bomba.value(1 if comandos["bomba"] else 0)

    if "servo" in comandos:
        ajustar_servo(comandos["servo"])


def valor_ligado(valor):
    if isinstance(valor, str):
        valor = valor.strip().lower()
        return valor in ("1", "true", "on", "ligar", "ligado")

    return bool(valor)


def aplicar_comando_individual(atuador, valor):
    if atuador == "led_sala":
        led_sala.value(1 if valor_ligado(valor) else 0)
    elif atuador == "led_quintal":
        led_quintal.value(1 if valor_ligado(valor) else 0)
    elif atuador == "buzzer":
        buzzer.value(1 if valor_ligado(valor) else 0)
    elif atuador == "bomba":
        rele_bomba.value(1 if valor_ligado(valor) else 0)
    elif atuador == "servo":
        ajustar_servo(valor)
    else:
        print("Atuador desconhecido:", atuador)


def publicar_estado_atual():
    if mqtt:
        publicar_sensores(mqtt, ler_sensores())


def mensagem_recebida(topic, msg):
    global mqtt
    topico = topic.decode()
    mensagem = msg.decode()
    print("MQTT recebido:", topico, mensagem)

    try:
        if topico == TOPIC_COMANDOS or topico == TOPIC_COMANDOS_GERAL:
            comandos = ujson.loads(mensagem)
            aplicar_comandos(comandos)
        elif topico.startswith("casa/eloisa/comandos/"):
            atuador = topico.split("/")[-1]
            aplicar_comando_individual(atuador, mensagem)

        if mqtt:
            publicar_sensores(mqtt, ler_sensores())
    except Exception as e:
        print("Comando MQTT invalido:", e)


def conectar_mqtt():
    print("Conectando ao MQTT HiveMQ...")
    print("Broker:", MQTT_BROKER, "Porta:", MQTT_PORT, "SSL:", MQTT_SSL)
    mostrar_oled("Conectando", "MQTT HiveMQ")
    gc.collect()

    client = MQTTClient(
        client_id=CLIENT_ID,
        server=MQTT_BROKER,
        port=MQTT_PORT,
        user=MQTT_USER,
        password=MQTT_PASSWORD,
        keepalive=60,
        ssl=MQTT_SSL,
    )
    client.set_callback(mensagem_recebida)
    gc.collect()
    try:
        client.connect()
    except IndexError as e:
        print("Falha na conexao MQTT: o broker fechou a conexao antes do CONNACK.")
        print("Confira host, porta, SSL e credenciais.")
        print("No Wokwi use broker.hivemq.com, porta 1883, SSL False e usuario/senha vazios.")
        print("No HiveMQ Cloud use porta 8883, SSL True e usuario/senha preenchidos.")
        raise e
    client.subscribe(TOPIC_COMANDOS)
    client.subscribe(TOPIC_COMANDOS_GERAL)
    client.subscribe(TOPIC_COMANDOS_ATUADORES)
    client.publish(TOPIC_STATUS, "online", retain=True)

    print("MQTT conectado!")
    print("Publicando sensores em:", TOPIC_SENSORES)
    print("Publicando sensores tambem em:", TOPIC_SENSORES_GERAL)
    print("Recebendo comandos em:", TOPIC_COMANDOS)
    print("Recebendo comandos gerais em:", TOPIC_COMANDOS_GERAL)
    print("Recebendo comandos por atuador em:", TOPIC_COMANDOS_ATUADORES)
    mostrar_oled("MQTT OK", "HiveMQ", CLIENT_ID[:16])

    return client


def ler_distancia():
    trig.off()
    time.sleep_us(2)
    trig.on()
    time.sleep_us(10)
    trig.off()

    duracao = machine.time_pulse_us(echo, 1, 30000)

    if duracao < 0:
        return 0.0

    return (duracao * 0.0343) / 2


def ler_sensores():
    sensor_dht.measure()

    return {
        "temperatura": sensor_dht.temperature(),
        "umidade": sensor_dht.humidity(),
        "movimento": pir.value(),
        "distancia_cm": round(ler_distancia(), 1),
        "ldr": ldr.read(),
        "gas": sensor_gas.read(),
        "atuadores": {
            "led_sala": led_sala.value(),
            "led_quintal": led_quintal.value(),
            "buzzer": buzzer.value(),
            "bomba": rele_bomba.value(),
            "servo": servo_graus,
        },
    }


def atualizar_display(dados):
    alerta = "! Movimento" if dados["movimento"] else ""
    
    mostrar_oled(
        "=== ELOISA ===",
        "Temp:{}C Umid:{}%".format(int(dados["temperatura"]), int(dados["umidade"])),
        "Agua:{}cm Gas:{}".format(int(dados["distancia_cm"]), int(dados["gas"]/100)),
        "Luz:{} PIR:{}".format(int(dados["ldr"]/100), dados["movimento"]),
        alerta,
        "HiveMQ: OK",
    )


def publicar_sensores(client, dados):
    payload = ujson.dumps(dados)
    client.publish(TOPIC_SENSORES, payload, retain=True)
    client.publish(TOPIC_SENSORES_GERAL, payload, retain=True)
    print("MQTT publicado:", payload)


def html_estado(valor):
    return "Ligado" if valor else "Desligado"


def montar_pagina_web(dados):
    a = dados["atuadores"]
    movimento = "Movimento detectado" if dados["movimento"] else "Sem movimento"
    return """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="5">
<title>Casa Eloisa</title>
<style>
body{{font-family:Arial,sans-serif;background:#f4f7f9;margin:0;color:#17202a}}
header{{background:#0b8fb3;color:white;padding:16px 20px}}
main{{max-width:980px;margin:18px auto;padding:0 12px;display:grid;gap:14px}}
section{{background:white;border-radius:8px;padding:16px;box-shadow:0 2px 10px rgba(20,35,50,.08)}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}}
.item{{border:1px solid #dde5ea;border-radius:8px;padding:12px}}
.valor{{font-size:24px;font-weight:700;margin-top:6px}}
.acoes{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}}
button{{border:0;border-radius:6px;padding:10px 12px;margin:3px;background:#0b8fb3;color:white;font-weight:700;cursor:pointer}}
button.off{{background:#697781}}
input[type=number]{{width:72px;padding:9px;border:1px solid #cfd8df;border-radius:6px}}
</style>
</head>
<body>
<header><h2>Casa Eloisa - ESP32</h2></header>
<main>
<section>
<h3>Sensores em tempo real</h3>
<div class="grid">
<div class="item">Temperatura<div class="valor">{temperatura} C</div></div>
<div class="item">Umidade<div class="valor">{umidade} %</div></div>
<div class="item">Agua<div class="valor">{distancia_cm} cm</div></div>
<div class="item">Luminosidade<div class="valor">{ldr}</div></div>
<div class="item">Gas<div class="valor">{gas}</div></div>
<div class="item">PIR<div class="valor">{movimento}</div></div>
</div>
</section>
<section>
<h3>Atuadores</h3>
<div class="acoes">
{card_led_sala}
{card_led_quintal}
{card_buzzer}
{card_bomba}
<div class="item">
<strong>Servo</strong><br>Status: {servo} graus
<form action="/cmd" method="get">
<input type="hidden" name="atuador" value="servo">
<input type="number" name="valor" min="0" max="180" value="{servo}">
<button type="submit">Ajustar</button>
</form>
</div>
</div>
</section>
</main>
</body>
</html>""".format(
        temperatura=dados["temperatura"],
        umidade=dados["umidade"],
        distancia_cm=dados["distancia_cm"],
        ldr=dados["ldr"],
        gas=dados["gas"],
        movimento=movimento,
        servo=a["servo"],
        card_led_sala=montar_card_botao("LED sala", "led_sala", a["led_sala"]),
        card_led_quintal=montar_card_botao("LED quintal", "led_quintal", a["led_quintal"]),
        card_buzzer=montar_card_botao("Buzzer", "buzzer", a["buzzer"]),
        card_bomba=montar_card_botao("Bomba", "bomba", a["bomba"]),
    )


def montar_card_botao(nome, atuador, estado):
    return """<div class="item">
<strong>{}</strong><br>Status: {}
<form action="/cmd" method="get">
<input type="hidden" name="atuador" value="{}">
<button name="valor" value="1" type="submit">Ligar</button>
<button name="valor" value="0" type="submit" class="off">Desligar</button>
</form>
</div>""".format(nome, html_estado(estado), atuador)


def iniciar_web_server():
    servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    servidor.bind(("0.0.0.0", 80))
    servidor.listen(1)
    servidor.setblocking(False)
    print("Pagina web do ESP32: http://{}/".format(network.WLAN(network.STA_IF).ifconfig()[0]))
    return servidor


def parametros_url(caminho):
    params = {}
    if "?" not in caminho:
        return params

    query = caminho.split("?", 1)[1]
    for parte in query.split("&"):
        if "=" in parte:
            chave, valor = parte.split("=", 1)
            params[chave] = valor.replace("+", " ")

    return params


def responder_http(cliente, status, content_type, corpo):
    cliente.send("HTTP/1.1 {}\r\n".format(status).encode())
    cliente.send("Content-Type: {}\r\n".format(content_type).encode())
    cliente.send("Connection: close\r\n\r\n".encode())
    cliente.send(corpo.encode() if isinstance(corpo, str) else corpo)


def processar_web_server(servidor):
    try:
        cliente, endereco = servidor.accept()
    except OSError:
        return

    try:
        requisicao = cliente.recv(1024).decode("utf-8", "ignore")
        primeira_linha = requisicao.split("\r\n")[0]
        partes = primeira_linha.split(" ")
        caminho = partes[1] if len(partes) > 1 else "/"

        if caminho.startswith("/cmd"):
            params = parametros_url(caminho)
            atuador = params.get("atuador", "")
            valor = params.get("valor", "0")
            aplicar_comando_individual(atuador, valor)
            publicar_estado_atual()
            responder_http(
                cliente,
                "200 OK",
                "text/html",
                "<html><head><meta http-equiv='refresh' content='0;url=/'></head><body>OK</body></html>",
            )
        elif caminho.startswith("/json"):
            responder_http(cliente, "200 OK", "application/json", ujson.dumps(ler_sensores()))
        else:
            responder_http(cliente, "200 OK", "text/html", montar_pagina_web(ler_sensores()))
    except Exception as e:
        print("Erro web:", e)
    finally:
        cliente.close()


def detectar_alertas(dados):
    alertas = []

    if dados["temperatura"] >= LIMITE_TEMPERATURA:
        alertas.append("Temperatura alta: {} C".format(dados["temperatura"]))

    if dados["gas"] >= LIMITE_GAS:
        alertas.append("Gas em nivel alto: {}".format(dados["gas"]))

    if dados["distancia_cm"] <= LIMITE_AGUA_CM:
        alertas.append("Nivel de agua baixo/distancia critica: {} cm".format(dados["distancia_cm"]))

    if dados["movimento"] == 1:
        alertas.append("Movimento detectado pelo sensor PIR")

    return alertas


def enviar_google_sheets(dados, tipo, alertas=None):
    if not ENVIAR_GOOGLE_DIRETO:
        return

    if GOOGLE_SCRIPT_URL.startswith("COLE_AQUI"):
        print("Google Sheets nao configurado: informe GOOGLE_SCRIPT_URL")
        return

    if alertas is None:
        alertas = []

    payload = {
        "tipo": tipo,
        "data_hora": time.time(),
        "alertas": "; ".join(alertas),
        "temperatura": dados["temperatura"],
        "umidade": dados["umidade"],
        "distancia_cm": dados["distancia_cm"],
        "ldr": dados["ldr"],
        "gas": dados["gas"],
        "movimento": dados["movimento"],
        "atuadores": dados["atuadores"],
    }

    try:
        import urequests

        socket.setdefaulttimeout(10)
        resposta = urequests.post(
            GOOGLE_SCRIPT_URL,
            data=ujson.dumps(payload),
            headers={"Content-Type": "application/json"},
        )

        print("Google Sheets:", tipo, resposta.text)
        resposta.close()

    except Exception as e:
        print("Erro Google Sheets:", tipo, e)
    finally:
        try:
            socket.setdefaulttimeout(None)
        except Exception:
            pass


def enviar_alerta_google_sheets(dados, alertas):
    enviar_google_sheets(dados, "alerta", alertas)


def registrar_sensores_google_sheets(dados):
    enviar_google_sheets(dados, "registro", [])


def processar_alertas(dados):
    global ultimo_alerta

    alertas = detectar_alertas(dados)

    if not alertas:
        return

    agora = time.ticks_ms()
    if ultimo_alerta and time.ticks_diff(agora, ultimo_alerta) < INTERVALO_ALERTA_MS:
        return

    print("ALERTA:", "; ".join(alertas))
    enviar_alerta_google_sheets(dados, alertas)
    ultimo_alerta = agora


def processar_registro_periodico(dados):
    global ultimo_registro_sheets

    agora = time.ticks_ms()
    if ultimo_registro_sheets and time.ticks_diff(agora, ultimo_registro_sheets) < INTERVALO_REGISTRO_SHEETS_MS:
        return

    registrar_sensores_google_sheets(dados)
    ultimo_registro_sheets = agora


# ==========================================
# 4. LOOP PRINCIPAL
# ==========================================

print("Iniciando Sistema de Monitoramento MQTT...")
ajustar_servo(90)
wlan = conectar_wifi()
gc.collect()
mqtt = conectar_mqtt()
gc.collect()
web_server = iniciar_web_server()

ultimo_envio = time.ticks_ms()
ultimo_registro_sheets = time.ticks_ms()

while True:
    try:
        processar_web_server(web_server)
        mqtt.check_msg()

        agora = time.ticks_ms()
        if time.ticks_diff(agora, ultimo_envio) >= INTERVALO_PUBLICACAO_MS:
            dados = ler_sensores()
            atualizar_display(dados)
            publicar_sensores(mqtt, dados)
            processar_alertas(dados)
            processar_registro_periodico(dados)
            ultimo_envio = agora

    except OSError as e:
        print("Falha de conexao, tentando reconectar:", e)
        time.sleep(3)
        conectar_wifi()
        if web_server is None:
            web_server = iniciar_web_server()
        mqtt = conectar_mqtt()

    except Exception as e:
        print("Erro durante a leitura/publicacao:", e)
        time.sleep(2)

    time.sleep(0.1)

