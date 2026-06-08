const EMAIL_PROPRIETARIO = ""; // Opcional: preencha se quiser enviar para outro e-mail.
const ABA_ALERTAS = "Alertas";
const ABA_REGISTROS = "Registros";

function doGet() {
  const dadosTeste = {
    alertas: "Teste manual de email",
    temperatura: 0,
    umidade: 0,
    distancia_cm: 0,
    ldr: 0,
    gas: 0,
    movimento: 0,
    atuadores: {}
  };

  enviarEmail_(dadosTeste);

  return ContentService
    .createTextOutput(JSON.stringify({
      ok: true,
      mensagem: "Email de teste enviado",
      quota_restante: MailApp.getRemainingDailyQuota()
    }))
    .setMimeType(ContentService.MimeType.JSON);
}

function doPost(e) {
  try {
    const dados = JSON.parse(e.postData.contents);
    const planilha = SpreadsheetApp.getActiveSpreadsheet();
    const tipo = dados.tipo || "alerta";
    const aba = obterOuCriarAba_(planilha, tipo);

    aba.appendRow([
      new Date(),
      tipo,
      dados.alertas || "",
      dados.temperatura || "",
      dados.umidade || "",
      dados.distancia_cm || "",
      dados.ldr || "",
      dados.gas || "",
      dados.movimento || "",
      JSON.stringify(dados.atuadores || {})
    ]);

    if (tipo === "alerta") {
      enviarEmail_(dados);
    }

    return ContentService
      .createTextOutput(JSON.stringify({
        ok: true,
        mensagem: tipo === "alerta" ? "Alerta registrado e email enviado" : "Registro periodico salvo",
        quota_restante: MailApp.getRemainingDailyQuota()
      }))
      .setMimeType(ContentService.MimeType.JSON);
  } catch (erro) {
    return ContentService
      .createTextOutput(JSON.stringify({
        ok: false,
        erro: String(erro)
      }))
      .setMimeType(ContentService.MimeType.JSON);
  }
}

function obterOuCriarAba_(planilha, tipo) {
  const nomeAba = tipo === "registro" ? ABA_REGISTROS : ABA_ALERTAS;
  let aba = planilha.getSheetByName(nomeAba);

  if (!aba) {
    aba = planilha.insertSheet(nomeAba);
  }

  if (aba.getLastRow() === 0) {
    aba.appendRow([
      "Data/hora",
      "Tipo",
      "Alertas",
      "Temperatura",
      "Umidade",
      "Distancia cm",
      "LDR",
      "Gas",
      "Movimento",
      "Atuadores"
    ]);
  }

  return aba;
}

function obterEmailProprietario_() {
  return EMAIL_PROPRIETARIO || Session.getEffectiveUser().getEmail();
}
function enviarEmail_(dados) {
  const assunto = "Alerta residencial - Casa Eloisa";
  const corpo = [
    "Um alerta foi detectado na residencia.",
    "",
    "Alertas: " + (dados.alertas || ""),
    "Temperatura: " + dados.temperatura + " C",
    "Umidade: " + dados.umidade + " %",
    "Distancia da agua: " + dados.distancia_cm + " cm",
    "Luminosidade: " + dados.ldr,
    "Gas: " + dados.gas,
    "Movimento: " + dados.movimento,
    "",
    "Data/hora: " + new Date().toLocaleString("pt-BR")
  ].join("\n");

  MailApp.sendEmail(obterEmailProprietario_(), assunto, corpo);
}
