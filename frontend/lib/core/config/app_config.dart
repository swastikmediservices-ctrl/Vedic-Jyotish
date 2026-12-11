/// Application configuration for backend URL and optional Auth providers.
class AppConfig {
  const AppConfig._();

  /// Base URL of the FastAPI Vedic Astrology backend.
  /// Can be overridden at build/run time via `--dart-define=API_BASE_URL=...`
  /// or updated dynamically in the onboarding developer settings.
  static const String defaultApiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://127.0.0.1:8000',
  );

  /// Optional Supabase Auth configuration for live Phone OTP / Google OAuth.
  static const String supabaseUrl = String.fromEnvironment('SUPABASE_URL', defaultValue: '');
  static const String supabaseAnonKey = String.fromEnvironment('SUPABASE_ANON_KEY', defaultValue: '');

  /// Optional development HS256 secret when testing locally without Supabase/Firebase OAuth.
  static const String devJwtSecret = String.fromEnvironment('DEV_JWT_SECRET', defaultValue: '');

  static const String nominatimSearchUrl = 'https://nominatim.openstreetmap.org/search';
}
