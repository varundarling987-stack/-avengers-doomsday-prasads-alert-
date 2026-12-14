# Avengers: Doomsday — Prasads Multiplex Ticket Alert

Configuration:
- Movie: Avengers: Doomsday
- City: Hyderabad
- Theatre: Prasads Multiplex
- Date: 2026-12-17
- Seat preference: Any available seats
- Alerts: Telegram + WhatsApp
- Booking page: https://in.bookmyshow.com/cinemas/HYD/prasads-multiplex-hyderabad/buytickets/PRHN/20261217

## Important: availability data source

This project deliberately does **not** scrape BookMyShow or call undocumented/private app APIs. BookMyShow's terms prohibit scraping without express written permission. The monitor requires an authorized JSON availability feed supplied by BookMyShow, the theatre, or another provider that has permission to share it.

The workflow and notification code are complete, but it will not detect ticket openings until `AVAILABILITY_FEED_URL` points to such a permitted feed. The public booking page above is included as the one-tap booking link, not scraped by this project.

Expected feed JSON:

```json
{
  "movie": "Avengers: Doomsday",
  "theatre": "Prasads Multiplex",
  "date": "2026-12-17",
  "status": "open",
  "shows": [
    {
      "time": "08:00 AM",
      "availability": "available",
      "booking_url": "https://in.bookmyshow.com/cinemas/HYD/prasads-multiplex-hyderabad/buytickets/PRHN/20261217"
    }
  ]
}
```

`status` may be `open`, `available`, or `closed`. A show can use `available`, `fast filling`, or `closed`.

## 1. Create the Telegram bot

1. Open Telegram and message [@BotFather](https://t.me/BotFather).
2. Send `/newbot`, follow the prompts, and copy the bot token.
3. Open your new bot and send it `/start`.
4. Obtain your chat ID by opening this URL in a browser (replace TOKEN):
   `https://api.telegram.org/botTOKEN/getUpdates`
5. In the JSON response, find `message.chat.id`.

Keep the token private. Never commit it to the repository.

## 2. Set up WhatsApp Cloud API

1. Create or use a Meta developer app at https://developers.facebook.com/.
2. Add the WhatsApp product and configure a WhatsApp Business phone number.
3. In WhatsApp > API Setup, note the Phone Number ID and create a long-lived access token with the required WhatsApp messaging permissions.
4. Add and get approval for a WhatsApp message template named `movie_ticket_alert`, language `en_US`, with a body such as:

   `Booking alert: {{1}} at {{2}} on {{3}}. Shows: {{4}}. Open your saved BookMyShow link to choose seats.`

5. Make sure the recipient has opted in and use the full international number, e.g. `91XXXXXXXXXX`.

WhatsApp generally requires an approved template for business-initiated messages outside the customer-service window. Meta may change dashboard labels and API versions.

## 3. Create the GitHub repository

1. Create a new repository named `avengers-doomsday-prasads-alert`.
2. Upload all project files, preserving `.github/workflows/alert.yml`.
3. In Settings > Secrets and variables > Actions, add these **Repository secrets**:

| Secret | Value |
|---|---|
| `AVAILABILITY_FEED_URL` | URL of your authorized JSON feed |
| `TELEGRAM_BOT_TOKEN` | Token from BotFather |
| `TELEGRAM_CHAT_ID` | Your Telegram chat ID |
| `WA_ACCESS_TOKEN` | Meta WhatsApp Cloud API token |
| `WA_PHONE_NUMBER_ID` | Meta phone number ID |
| `WA_TO` | Your WhatsApp number with country code |

4. Under Actions > General, ensure workflows are enabled and the workflow has permission to write repository contents if required by your chosen state-persistence approach.
5. Open Actions and run **Movie Ticket Availability Alert** manually once.

Optional repository variables:
- `WA_TEMPLATE_NAME` = `movie_ticket_alert`
- `WA_LANGUAGE` = `en_US`

## 4. Test before relying on it

- Test Telegram separately by sending `/start` to your bot.
- Test the WhatsApp template from Meta's API setup or a small test run.
- Test the JSON feed with the sample schema above.
- Run the workflow manually and inspect its logs.
- Do not rely on an alert as a guarantee of seats; select and pay on BookMyShow yourself.

## 5. Scheduling and limitations

GitHub Actions scheduled workflows have a minimum interval of five minutes. Runs can be delayed, particularly during high load. They are not a true instant-push service. For lower latency, use an authorized webhook from the ticketing provider if one is available.

This bot only alerts; it does not choose seats, reserve tickets, bypass queues/CAPTCHA, or make payments.
