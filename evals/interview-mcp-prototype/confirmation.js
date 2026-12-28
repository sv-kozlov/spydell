const $ = selector => document.querySelector(selector)

// Send the exact review once. Never leave a second copy in the host's model context.
export async function shareSummary(app,answer,continueChat) {
  const status=$("#status")
  if (!continueChat || !app?.getHostCapabilities()?.message?.text) {
    status.textContent="Итог остался в карточке"
    $("#hint").textContent="Чтобы продолжить беседу, скопируйте итог в чат."
    return
  }
  status.textContent="Отправляем итог…"
  $("#hint").textContent="Если клиент попросит подтверждение, проверьте сообщение."
  try {
    const result=await app.sendMessage({role:"user",content:[{type:"text",text:answer}]})
    if (result.isError) {
      status.textContent="Клиент отклонил сообщение"
      $("#hint").textContent="Итог можно скопировать в чат вручную."
      return
    }
    status.textContent="Клиент принял сообщение"
    $("#hint").textContent="Продолжение появится в этом чате."
  } catch {
    status.textContent="Отправка не подтверждена"
    $("#hint").textContent="Проверьте чат перед ручной отправкой."
  }
}
