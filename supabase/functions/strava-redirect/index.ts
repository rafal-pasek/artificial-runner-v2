Deno.serve((req: Request) => {
  const url = new URL(req.url);
  const code = url.searchParams.get("code");
  const error = url.searchParams.get("error");
  const state = url.searchParams.get("state");

  const base = state ?? "artificialrunner://redirect";

  let redirectUrl: string;
  if (error) {
    redirectUrl = `${base}?error=${encodeURIComponent(error)}`;
  } else if (code) {
    redirectUrl = `${base}?code=${encodeURIComponent(code)}`;
  } else {
    redirectUrl = `${base}?error=no_code`;
  }

  // For HTTP(S) URLs use a standard 302 redirect — it works reliably.
  // For custom schemes (deep links) fall back to HTML since browsers
  // won't follow a 302 to a non-HTTP scheme.
  if (redirectUrl.startsWith("http://") || redirectUrl.startsWith("https://")) {
    return Response.redirect(redirectUrl, 302);
  }

  const html = `<!DOCTYPE html>
<html>
  <head>
    <meta http-equiv="refresh" content="0;url=${redirectUrl}">
    <script>window.location.replace(${JSON.stringify(redirectUrl)})</script>
  </head>
  <body>
    <a href="${redirectUrl}">Tap here to return to the app</a>
  </body>
</html>`;

  return new Response(html, {
    headers: { "Content-Type": "text/html" },
  });
});
