# Jyotish Mitra — Vedic Astrology Flutter App

Cross-platform Flutter mobile & desktop/web app built with a calm, chat-first UI inspired by Reva, connected to the FastAPI Vedic Astrology backend.

## Architecture

- **State Management**: `flutter_riverpod` (`lib/providers/app_providers.dart`)
- **HTTP & SSE Streaming**: `dio` + custom UTF-8 Server-Sent Events parser (`lib/core/network/sse_client.dart`)
- **Voice & Lip-Sync Avatar**: `record` (mic capture), `audioplayers` (TTS playback), `lottie` + real-time viseme `CustomPainter` (`lib/features/chat/widgets/talking_avatar.dart`)
- **Location Search**: OpenStreetMap Nominatim API (`lib/services/nominatim_service.dart`)
- **Screens & Tabs**:
  - `OnboardingScreen`: Phone / Google / Bearer JWT login + Birth details + Nominatim place autocomplete
  - **Tab 1 (`ChatTab`)**: Independent **Speak in (Input)** and **Reply in (Output)** language dropdowns, Lottie **Talking Avatar** with real-time viseme lip-sync (and amplitude fallback), Mic voice recording (`/api/voice-chat`), streaming text chat, quick-ask chips, and replayable audio bubbles
  - **Tab 2 (`DailyHomeTab`)**: Today's Panchang (Tithi, Nakshatra, Yoga, Karana, Vara, Sunrise/Sunset) + Daily AI Insight (horoscope, lucky colour, lucky number)
  - **Tab 3 (`KundliRemediesTab`)**: Toggleable North Indian (Diamond) & South Indian (4x4 Grid) Kundli charts (`CustomPainter`), Planetary Table, Vimshottari Dasha timeline, and interactive Remedies checklist

## Running Locally

```powershell
cd frontend
flutter create .   # Generates platform folders (android/, ios/, web/, windows/) if not present
flutter pub get
flutter run --dart-define=API_BASE_URL=http://127.0.0.1:8000 --dart-define=DEV_JWT_SECRET=your-backend-jwt-secret
```

## Running Tests & Analysis

```powershell
flutter analyze
flutter test
```
