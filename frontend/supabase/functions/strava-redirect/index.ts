import "@supabase/functions-js/edge-runtime.d.ts";

const APP_SCHEME = "artificialrunner";

Deno.serve((req) => {
  const url = new URL(req.url);
  const code = url.searchParams.get("code");
  const error = url.searchParams.get("error");
  const scope = url.searchParams.get("scope");

  // Build the deep link back into the app
  const params = new URLSearchParams();
  if (code) params.set("code", code);
  if (error) params.set("error", error);
  if (scope) params.set("scope", scope);

  const deepLink = `${APP_SCHEME}://redirect?${params.toString()}`;

  // Redirect to the app
  return new Response(null, {
    status: 302,
    headers: { Location: deepLink },
  });
});
