# Google Play Store Launch Checklist — Jyotish Mitra (Vedic Astrology)

A practical checklist covering Privacy Policy, Data Safety disclosures, Astrology disclaimers, transparent Razorpay monetization rules, and Flutter release builds (APK/AAB).

---

## 1. Privacy Policy & Google Play Data Safety Requirements

Google Play requires a publicly hosted **Privacy Policy URL** (both on the Play Console listing and linked inside the app before sign-in) that clearly discloses:

- **Personal & Birth Data Collected:**
  - User ID, Name, Email / Phone Number (for authentication via Supabase Auth / Firebase Auth).
  - Date of Birth (DOB), Time of Birth (TOB), and Birth Place coordinates (Latitude, Longitude, Timezone) strictly to compute Vedic Kundli, Panchang, and Vimshottari Dasha.
- **Audio & Microphone Data (`RECORD_AUDIO` permission):**
  - Clarify that microphone audio is recorded **only** when the user explicitly taps the Mic button, sent securely over HTTPS to `/api/voice-chat` for speech transcription, and not stored permanently as raw audio files.
- **Chat History & Remedies:**
  - Disclose that the last 10+ messages (`chat_messages`) and saved Vedic remedies (`remedies`) are stored in PostgreSQL/Supabase to maintain conversation continuity and the user's checklist.
- **Third-Party Data Processors:**
  - **Google Gemini API:** Receives anonymized astrological context JSON and user prompts/audio for generating responses.
  - **Azure Cognitive Services / ElevenLabs:** Receives only the AI reply text for speech synthesis & viseme generation.
  - **OpenStreetMap Nominatim:** Receives birth city search strings (no user identity).
  - **Razorpay:** Processes UPI/card checkout transactions under PCI-DSS compliance; backend stores only `razorpay_order_id`, `razorpay_payment_id`, amount, and status.
- **Account & Data Deletion:**
  - Provide an in-app **"Delete Account / Reset Data"** option plus a public web deletion request URL (Play Store Data Deletion requirement) that cascades deletion across `users`, `chat_messages`, `remedies`, and `payment_orders`.

---

## 2. Standard Astrology & Entertainment Disclaimers

Display the following notice clearly in Onboarding and inside the App Info/Account menu:

> *"Vedic Astrology (Jyotish) calculations, daily horoscopes, remedies, and AI guidance provided by Jyotish Mitra are intended solely for cultural, spiritual reflection, and entertainment purposes. They do not constitute medical, psychological, legal, marital, or financial advice. Always consult qualified professionals for health, legal, or investment decisions."*

- Ensure the AI persona remains **non-fatalistic** (no fear-mongering, no doom predictions, no medical diagnoses, and no coercive upselling of expensive rituals/gemstones).

---

## 3. Transparent Monetization & Billing Compliance

- **Free Tier Clearly Shown:** Every new account receives **5 free AI consultations** (`free_credits = 5`) clearly displayed in the UI.
- **No Hidden Auto-Mandates:** Both Razorpay plans (`₹99` for 25 consultation credits and `₹299` for a 30-day unlimited pass) are **one-time payments** (`auto_mandate: false`). Users are never silently enrolled in UPI AutoPay or recurring card charges.
- **Google Play Billing Note (Digital Goods Policy):**
  - If distributing on Google Play in jurisdictions/categories where Google Play Billing applies to in-app digital consultations/credits, verify current **Google Play User Choice Billing / Alternative Billing (India)** eligibility or integrate `in_app_purchase` alongside Razorpay as required by Play Console policy.

---

## 4. Production Backend Security Pre-Flight

- [ ] Set a strong `SUPABASE_JWT_SECRET` / `FIREBASE_PROJECT_ID` and never commit `.env` to Git.
- [ ] Configure `CORS_ORIGINS` to explicit production domain(s) rather than `*`.
- [ ] Run `alembic upgrade head` against managed PostgreSQL (Supabase / Render / Railway).
- [ ] Configure `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, and `RAZORPAY_WEBHOOK_SECRET` and register `https://<your-api-domain>/api/payments/verify-webhook` in the Razorpay Dashboard (`payment.captured`, `order.paid`).
- [ ] Verify `CHAT_RATE_LIMIT` (default `15/minute`) and `/health` check monitor.

---

## 5. Flutter Release APK & AAB Build Commands

### A. Generate Android Release Keystore (one-time)

```powershell
keytool -genkey -v -keystore android\app\upload-keystore.jks `
  -keyalg RSA -keysize 2048 -validity 10000 -alias upload
```

Create `frontend/android/key.properties` (**do not commit this file**):

```properties
storePassword=<YOUR_STORE_PASSWORD>
keyPassword=<YOUR_KEY_PASSWORD>
keyAlias=upload
storeFile=upload-keystore.jks
```

### B. Ensure Platform Runner Exists & Clean Build

```powershell
cd frontend
flutter create .
flutter pub get
flutter analyze --no-fatal-infos
flutter test
```

### C. Build Signed Release AAB (Recommended for Google Play Console)

```powershell
flutter build appbundle --release `
  --obfuscate `
  --split-debug-info=build/debug-info `
  --dart-define=API_BASE_URL=https://api.yourdomain.com `
  --dart-define=SUPABASE_URL=https://your-project.supabase.co `
  --dart-define=SUPABASE_ANON_KEY=your-supabase-anon-key
```

Output bundle: `frontend/build/app/outputs/bundle/release/app-release.aab`

### D. Build Release APK (For Direct Testing / QA Sideloading)

```powershell
flutter build apk --release --split-per-abi `
  --dart-define=API_BASE_URL=https://api.yourdomain.com `
  --dart-define=SUPABASE_URL=https://your-project.supabase.co `
  --dart-define=SUPABASE_ANON_KEY=your-supabase-anon-key
```

Output APKs: `frontend/build/app/outputs/flutter-apk/app-arm64-v8a-release.apk` (and `armeabi-v7a` / `x86_64`).
