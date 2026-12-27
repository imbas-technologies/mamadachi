import type { APIRoute } from "astro";
import { getSecret } from "astro:env/server";
import { readEmail } from "../../lib/email.mjs";

export const prerender = false;

// The form works without JavaScript: it posts here and lands on a plain page.
// With JavaScript, the page asks for JSON and shows the answer in place.
export const POST: APIRoute = async ({ request, redirect }) => {
  const wantsJson = request.headers.get("accept")?.includes("application/json");
  const answer = (ok: boolean, status: number) =>
    wantsJson ? Response.json({ ok }, { status }) : redirect(ok ? "/joined" : "/signup-problem", 303);

  let form: FormData;
  try {
    form = await request.formData();
  } catch {
    return answer(false, 400);
  }
  // People can't see this field, so only bots fill it in.
  if (form.get("website")) return answer(true, 200);

  const email = readEmail(form.get("email"));
  if (!email) return answer(false, 400);
  // Leave the box out when it isn't ticked, so signing up again can't undo an earlier yes.
  const row = { email, ...(form.get("wants_to_test") === "yes" && { wants_to_test: true }) };

  const url = getSecret("SUPABASE_URL");
  const key = getSecret("SUPABASE_SECRET_KEY");
  if (!url || !key) {
    if (import.meta.env.DEV) {
      console.log("Waitlist signup (not saved, Supabase isn't set up):", row);
      return answer(true, 200);
    }
    console.error("Waitlist signup failed: SUPABASE_URL or SUPABASE_SECRET_KEY is missing");
    return answer(false, 503);
  }

  try {
    // Signing up twice looks the same as once, so nobody can check who is on the list.
    const saved = await fetch(`${url}/rest/v1/waitlist?on_conflict=email`, {
      method: "POST",
      headers: { apikey: key, "Content-Type": "application/json", Prefer: "resolution=merge-duplicates,return=minimal" },
      body: JSON.stringify(row),
      signal: AbortSignal.timeout(8000),
    });
    if (!saved.ok) throw new Error(`Supabase answered ${saved.status}: ${await saved.text()}`);
  } catch (error) {
    console.error("Waitlist signup failed:", error);
    return answer(false, 502);
  }
  return answer(true, 200);
};
