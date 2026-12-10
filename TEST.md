# Test Login Information — Kisti Apa

Use these demo accounts to log in and explore the live application.
They are demo accounts with sample data, made for testing and evaluation.

**Live app:** https://somiti-kisti-agent-frontend.vercel.app

## Staff logins (email + password)

| Role | Email | Password | What you can see/do |
|---|---|---|---|
| Admin | `manager@somiti.local` | `manager123` | Everything: members, areas, loans, savings circles, payouts, rule-book ingest, AI chat |
| Manager | `supervisor@somiti.local` | `supervisor123` | His areas: read, propose members, collect payments, AI chat |
| Collector | `rahim@somiti.local` | `collector123` | Read, collect installment and savings payments, AI chat |
| Collector | `karim@somiti.local` | `collector123` | Read, collect payments, AI chat |
| Collector | `kamal@somiti.com` | `kamal12345` | Read, collect payments, AI chat |
| Collector | `sumon@somiti.com` | `sumon12345` | Read, collect payments, AI chat |

## Member portal login (phone + password)

| Phone | Password |
|---|---|
| `01677777001` | `livetest123` |

The member portal shows the member's own passbook: loan balance,
installments paid and due, and savings circle status.

## Things to try

1. Log in as **Admin** and open the dashboard, members, loans and
   Islamic ঘূর্ণায়মান সঞ্চয় (rotating savings) screens.
2. Open the **AI সহকারী (AI chat)** and ask in Bangla or Banglish,
   for example: `Sohel Rana r koto baki ache?` or `payout কখন দেওয়া হয়?`
3. Log in as a **Collector** and compare what he can and cannot see.
4. Log in to the **member portal** with the phone number above.

## Other links

- **Live API (Swagger):** https://somiti-kisti-agent.onrender.com/docs
- **GitHub repository:** https://github.com/SheikhNazmul/somiti-kisti-agent
- **Video:** https://drive.google.com/drive/folders/1CgAseSXaZ-yiKHK8Oes_dDUlKD1N24OU?usp=sharing

Note: the backend runs on a free tier, so the first request after a
quiet period can take up to a minute while the server wakes up.
