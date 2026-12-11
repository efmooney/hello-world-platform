"""Verification email hook.

Cloudflare Workers can't open SMTP connections, so plug in an HTTP email provider here
(Cloudflare Email Service, Resend, Postmark, SendGrid, ...). Until you do, this only logs.
"""


async def send_verification_email(email: str, token: str) -> None:
    # TODO: call your email provider's HTTP API with a link such as
    #   https://<your-site>/verify?token=<token>
    print(f"[email stub] verification requested for {email}")
