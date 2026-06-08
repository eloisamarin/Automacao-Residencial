# Sistema residencial ESP32 com MQTT HiveMQ

Este projeto publica os dados dos sensores no broker publico da HiveMQ e recebe comandos MQTT para acionar LEDs, buzzer, rele da bomba e servo.

## Broker

- Host: `broker.hivemq.com`
- Porta: `1883`
- Usuario/senha: vazio

Para a simulacao completa no Wokwi/VS Code, o projeto usa o broker publico da HiveMQ sem TLS. Isso evita erro de memoria do MicroPython durante `ssl.wrap_socket`.

## Topicos

O `CLIENT_ID` e gerado automaticamente no formato `esp32-eloisa-<id>`.

- Sensores: `casa/eloisa/<CLIENT_ID>/sensores`
- Sensores em topico fixo: `casa/eloisa/sensores`
- Status: `casa/eloisa/<CLIENT_ID>/status`
- Comandos individuais do dispositivo: `casa/eloisa/<CLIENT_ID>/comandos`
- Comandos gerais: `casa/eloisa/comandos`
- LED sala: `casa/eloisa/comandos/led_sala`
- LED quintal: `casa/eloisa/comandos/led_quintal`
- Buzzer: `casa/eloisa/comandos/buzzer`
- Bomba/rele: `casa/eloisa/comandos/bomba`
- Servo: `casa/eloisa/comandos/servo`

Para ver as mensagens dos sensores no cliente MQTT, assine `casa/eloisa/sensores`.
O topico `casa/eloisa/comandos` e usado para enviar comandos ao ESP32, entao ele nao recebe as leituras dos sensores.

## Exemplo de comando

Publique este JSON em `casa/eloisa/comandos`:

```json
{
  "led_sala": 1,
  "led_quintal": 1,
  "buzzer": 0,
  "bomba": 1,
  "servo": 90
}
```

Use `0` para desligar e `1` para ligar. O servo aceita valores de `0` a `180`.

## Node-RED Dashboard

Importe o arquivo `node-red-flow-hivemq-dashboard.json` no Node-RED:

1. Abra o menu do Node-RED.
2. Escolha `Import`.
3. Cole ou selecione o arquivo `node-red-flow-hivemq-dashboard.json`.
4. Abra o broker `HiveMQ Cloud Eloisa`.
5. Informe usuario e senha criados em `Gestao de Acessos` no HiveMQ Cloud.
6. Clique em `Deploy`.
7. Acesse o dashboard em `/ui`.

O dashboard recebe `casa/eloisa/sensores` e publica comandos nos topicos individuais dos atuadores.

O fluxo tambem inclui uma area de historico com graficos para:

- Temperatura
- Umidade
- Distancia da agua
- Luminosidade
- Gas

Se voce ja importou uma versao anterior, apague a aba antiga `Casa Eloisa MQTT` no Node-RED antes de importar novamente, ou importe em uma nova aba para evitar nos duplicados.

## Alertas no Google Sheets e email

O fluxo Node-RED detecta alertas e envia os dados para um Google Apps Script por HTTP POST.
O `main.py` tambem pode enviar os alertas diretamente para o mesmo Google Apps Script usando `urequests.post()`.

Alertas configurados:

- Temperatura maior ou igual a `40 C`
- Gas maior ou igual a `3000`
- Distancia da agua menor ou igual a `30 cm`
- Movimento detectado pelo PIR

Para configurar:

1. Crie uma planilha no Google Sheets.
2. Abra `Extensoes > Apps Script`.
3. Cole o conteudo de `google-apps-script-alertas.js`.
4. Troque `seu-email@gmail.com` pelo email do proprietario.
5. Clique em `Implantar > Nova implantacao`.
6. Escolha o tipo `App da Web`.
7. Em `Executar como`, selecione voce mesmo.
8. Em `Quem pode acessar`, selecione `Qualquer pessoa`.
9. Copie a URL gerada do App da Web.
10. No Node-RED, abra o no `Enviar alerta ao Google Sheets`.
11. Cole a URL no campo `URL`.
12. Clique em `Deploy`.

Cada alerta cria uma linha na aba `Alertas` e envia um email ao proprietario.

Para enviar direto pelo ESP32/Wokwi, cole a URL do Apps Script nesta linha do `main.py`:

```python
GOOGLE_SCRIPT_URL = "COLE_AQUI_A_URL_DO_GOOGLE_APPS_SCRIPT"
```

O ESP32 envia no maximo um alerta por minuto, para evitar varias linhas e varios emails repetidos enquanto o mesmo alerta continua ativo.

O ESP32 tambem registra os dados normais dos sensores a cada 2 horas:

```python
INTERVALO_REGISTRO_SHEETS_MS = 7200000
```

Esses registros vao para a aba `Registros` do Google Sheets e nao enviam email. Alertas vao para a aba `Alertas` e enviam email.

## Pagina web embarcada no ESP32

O `main.py` inicia um servidor HTTP na porta `80` do ESP32. O endereco aparece no terminal:

```text
Pagina web do ESP32: http://IP_DO_ESP32/
```

A pagina mostra sensores em tempo real e permite controlar individualmente:

- LED sala
- LED quintal
- Buzzer
- Bomba/rele
- Servo

Tambem existe o endpoint JSON:

```text
http://IP_DO_ESP32/json
```

No Wokwi para VS Code, o IP interno `10.x.x.x` do ESP32 nao abre diretamente no navegador do Windows. Use o encaminhamento configurado no `wokwi.toml`:

```text
http://127.0.0.1:8180/
http://127.0.0.1:8180/json
```

Nao use a aba `PORTAS` do VS Code para encaminhar `8080`, porque essa porta pode pertencer a outro servico local. O encaminhamento do ESP32 fica no `wokwi.toml`.

Se o encaminhamento HTTP do Wokwi nao funcionar no VS Code, use a pagina web MQTT local:

```powershell
py servidor_pagina_web.py
```

Depois abra:

```text
http://127.0.0.1:8090/
```

Essa pagina recebe `casa/eloisa/sensores` e envia comandos MQTT para `casa/eloisa/comandos/<atuador>`, controlando o ESP32 em tempo real pela mesma comunicacao bidirecional.

Se aparecer erro parecido com `MBEDTLS_ERR_RSA_PUBLIC_FAILED` ou `MBEDTLS_ERR_MPI_ALLOC_FAILED`, o ESP32 ficou sem memoria durante a conexao TLS com o HiveMQ Cloud. O `main.py` foi ajustado para economizar memoria antes do MQTT, mas, se ainda acontecer, reinicie o simulador Wokwi e execute novamente `py run_wokwi_paste.py`.

## Se nao aparecer no HiveMQ

1. O cliente web do HiveMQ Cloud mostra mensagens apenas do seu cluster privado.
   Se o ESP32 estiver usando `broker.hivemq.com`, ele esta em outro broker.

2. Para usar o broker publico, use um cliente MQTT conectado em:

   - Host: `broker.hivemq.com`
   - Porta: `8000` via WebSocket ou `1883` via MQTT
   - Topico para assinar: `casa/eloisa/#`

3. Para usar o HiveMQ Cloud do print, troque no `main.py`:

   ```python
   MQTT_BROKER = "SEU_CLUSTER.s1.eu.hivemq.cloud"
   MQTT_PORT = 8883
   MQTT_USER = "SEU_USUARIO"
   MQTT_PASSWORD = "SUA_SENHA"
   ```

   E a conexao MQTT precisa usar TLS/SSL.

4. No print, o Wokwi ainda parece estar publicando somente em:

   ```text
   casa/eloisa/<CLIENT_ID>/sensores
   ```

   Entao assine `casa/eloisa/#` para capturar todos os topicos.
