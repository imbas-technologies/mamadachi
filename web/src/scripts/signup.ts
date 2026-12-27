document.querySelectorAll<HTMLFormElement>("[data-signup]").forEach((form) => {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const says = form.querySelector<HTMLElement>(".form-says")!;
    const button = form.querySelector<HTMLButtonElement>(".cta")!;
    button.disabled = true;
    says.textContent = "Adding you…";
    try {
      const answer = await fetch(form.action, { method: "POST", body: new FormData(form), headers: { Accept: "application/json" } });
      if (!answer.ok) throw new Error(String(answer.status));
      form.classList.add("is-done");
      says.textContent = "You’re on the list. We’ll email you when you can order one.";
    } catch {
      says.textContent = "That didn’t save. Check the address and try again.";
      button.disabled = false;
    }
  });
});
