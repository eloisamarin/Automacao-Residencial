# Rodar o projeto no VS Code com Wokwi

## Arquivos principais

- `main.py`: codigo MicroPython do ESP32
- `diagram.json`: circuito do Wokwi
- `wokwi.toml`: configuracao do simulador no VS Code
- `ssd1306.py`: driver do display OLED
- `node-red-flow-hivemq-dashboard.json`: fluxo Node-RED
- `google-apps-script-alertas.js`: script do Google Sheets/email

## Extensoes e ferramentas

1. Instale o VS Code.
2. Instale a extensao `Wokwi for VS Code`.
3. Instale o `mpremote`:

```powershell
py -m pip install mpremote
```

## Simular

1. Abra esta pasta no VS Code.
2. Pressione `F1`.
3. Execute `Wokwi: Start Simulator`.
4. Nao rode `main.py` com o Python do Windows. Ele usa MicroPython e precisa rodar dentro do ESP32 simulado.

5. Com o simulador aberto, clique no terminal serial do Wokwi e pressione:

```text
Ctrl+C
Ctrl+A
```

O `Ctrl+C` para qualquer programa em execucao. O `Ctrl+A` coloca o REPL em modo Raw, que e necessario para o `mpremote`.

6. No terminal do VS Code, teste a conexao:

```powershell
py -m mpremote connect port:rfc2217://localhost:4000
```

Se aparecer o prompt `>>>`, pressione `Ctrl+]` para sair do `mpremote`.

7. Se o `mpremote` continuar com erro de Raw REPL, use o script auxiliar deste projeto:

```powershell
py run_wokwi_paste.py
```

Ele envia `ssd1306.py` e `main.py` para o ESP32 usando o modo paste do REPL e depois executa o `main.py`.

Depois que os arquivos ja foram enviados uma vez, use o modo rapido:

```powershell
py run_wokwi_paste.py --fast
```

Esse comando apenas executa o `main.py` que ja esta salvo no ESP32 simulado.

8. Alternativa com `mpremote`, caso funcione na sua maquina:

```powershell
py -m mpremote connect port:rfc2217://localhost:4000 run main.py
```

9. Se precisar copiar os arquivos para dentro do MicroPython, rode um comando por vez. Antes de cada comando, se aparecer `could not enter raw repl`, clique no terminal serial do Wokwi e pressione `Ctrl+A`.

```powershell
py -m mpremote connect port:rfc2217://localhost:4000 fs cp ssd1306.py :ssd1306.py
```

```powershell
py -m mpremote connect port:rfc2217://localhost:4000 fs cp main.py :main.py
```

```powershell
py -m mpremote connect port:rfc2217://localhost:4000 reset
```

## Observacoes

- O arquivo `wokwi.toml` usa a porta serial `4000`.
- A janela do simulador Wokwi precisa ficar visivel durante a execucao.
- Mantenha suas credenciais do HiveMQ e a URL do Google Apps Script configuradas no `main.py`.
