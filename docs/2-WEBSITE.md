# Website banao aur free mein host karo

Ek dukaan ke liye 10 se 15 minute, agar licence, photo aur stock ki file haath mein ho. Kahin code nahi likhna.

## Pehle dukaan se ye 4 cheezein lo

1. Drug licence ki photo (naam, number, dharak, pata usi se likhna hai)
2. Pharmacist ka naam, registration number aur passport size photo. Pharmacist se poochkar.
3. Stock ki file: billing software mein **Stock report**, phir **Export** ya **Save as Excel / CSV**
4. Phone number aur dukaan ka samay

## 5 step

App mein **Mere client**, phir **Nayi website banao**. Ya kisi dukaan ko kholkar **Iski website banao**: naam, pata aur
phone apne aap aa jaayega.

1. **Dukaan.** Licence dekhkar bharo. Do licence number hain toh comma lagao. Board ka rang dukaan ke asli board jaisa chuno.
2. **Pharmacist.** Naam, number, photo.
3. **Stock.** File daalo. Upar dukaan ka naam ya address ho toh bhi chalega, column ke naam badalne ki zaroorat nahi. Ek
   dawa ke kai batch jud jaate hain, khatam dawa nahi dikhti. Dukaandaar ginti ya MRP nahi dikhana chahta toh tick lagao.
4. **Live karo.** Neeche do tareeke hain.
5. **Poster.** Pata bante hi A4 poster ban jaata hai. Rangeen print, lamination, counter par. Phir apne phone se scan
   karke zaroor dekho.

Right side mein phone par website kaisi dikhegi woh dikhta rehta hai, aur aadesh ki list mein kya baaki hai.

## Free hosting: Cloudflare Pages

[Cloudflare](https://dash.cloudflare.com/sign-up) par ek baar free account banao. Website `naam.pages.dev` par chalegi, https ke saath.

### Tareeka 1: ek click

[Node.js LTS](https://nodejs.org) (22.12 ya naya) install hona chahiye. App mein **Cloudflare login** dabao, browser mein
Allow karo, phir **Live karo**. Pehli baar 1-2 minute lag sakte hain, kyunki Cloudflare ka apna tool (wrangler) download
hota hai. Aapka password app ke paas nahi aata.

### Tareeka 2: khud daalo

1. App se **site.zip** download karo.
2. [Workers & Pages](https://dash.cloudflare.com/?to=/:account/workers-and-pages) kholo, **Create application**,
   **Get started**, **Drag and drop your files**.
3. Naam likho (jaise `gupta-medical-rampur`), zip chhodo, **Deploy site** dabao.
4. Jo pata mila woh app mein likho aur **Daal diya** dabao.

Ek dukaan ke liye ek hi tareeka rakhna aasaan hai.

## Har hafte

Yahi woh kaam hai jiske dukaan paise deti hai.

1. App ke **Mere client** mein sabse purana stock upar hota hai. Dukaandaar se WhatsApp par file mangao.
2. Client kholo, Step 3 mein file daalo, **Dobara live karo**. Pata aur QR wahi rehte hain.

Khud daalte ho toh: Cloudflare mein us project ko kholo, **Create a new deployment**, Production, zip, **Save and deploy**.

Terminal se ek line: `python -m radar stock gupta-medical-rampur stock.xlsx --publish`

## Apna .in domain (zaroori nahi)

`guptamedical.in` jaisa pata achha lagta hai aur kisi company par depend nahi karta. Saal ka lagbhag ₹550 se ₹625 + GST
(December 2026). ₹1 wale offer mein doosre saal ka rate dekh lena.

1. Domain **dukaandaar ke naam aur email se** kharido. Woh uski cheez hai.
2. Cloudflare mein project kholo, **Custom domains**, **Set up a custom domain**, aur jo bataye woh karo.
3. App mein "Website ka pata" badlo. QR naya ban jaayega: **poster dobara print karna padega**. Isliye domain lena hai toh
   poster lagane se pehle lo.

## Free ki had

| | Free mein |
|---|---|
| Kitni website (project) ek account mein | 100 |
| Kitni baar update | 500 mahine mein. 100 dukaan, hafte mein ek baar = lagbhag 433 |
| Kitne log dekh sakte hain | Koi limit nahi, seedhi (static) website hai |

Naye account par shuru mein kam project bante hain: pehle din 50 website banane ka plan mat rakho.
[Cloudflare ki limits](https://developers.cloudflare.com/pages/platform/limits/)

GitHub Pages par dukaan ki website mat daalo: unke niyam mein business chalane ke liye mana hai
([niyam](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)).

## Dukaan chhodna chahe toh

`data/clients/<dukaan>/site.zip` de do, domain uske naam par hai hi. Website mein koi server ya database nahi hai: ye folder
kisi bhi hosting par chal jaata hai. Achhe se chhodoge toh woh doosri dukaan bhi batayega.
