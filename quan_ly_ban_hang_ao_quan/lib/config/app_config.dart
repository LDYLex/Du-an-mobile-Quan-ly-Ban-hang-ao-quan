import 'package:shared_preferences/shared_preferences.dart';

class AppConfig {
  static const String _prefBaseUrlKey = 'api_base_url';

  // URL backend đã deploy trên Render
  static const String productionBaseUrl = 'https://serverchoshopaoquan.onrender.com';

  // Có thể override khi build: flutter build apk --dart-define=API_BASE_URL=https://ten-app.onrender.com
  static const String _envBaseUrl = String.fromEnvironment('API_BASE_URL');

  static String get defaultBaseUrl {
    if (_envBaseUrl.isNotEmpty) return _cleanUrl(_envBaseUrl);
    return productionBaseUrl;
  }

  static String _currentBaseUrl = defaultBaseUrl;
  static String get baseUrl => _currentBaseUrl;

  static Future<void> load() async {
    final prefs = await SharedPreferences.getInstance();
    final saved = prefs.getString(_prefBaseUrlKey);
    if (saved != null && saved.trim().isNotEmpty) {
      _currentBaseUrl = _cleanUrl(saved);
    } else {
      _currentBaseUrl = defaultBaseUrl;
    }
  }

  static Future<void> setBaseUrl(String url) async {
    final cleaned = _cleanUrl(url);
    _currentBaseUrl = cleaned;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_prefBaseUrlKey, cleaned);
  }

  static String _cleanUrl(String raw) {
    var u = raw.trim();
    while (u.endsWith('/')) {
      u = u.substring(0, u.length - 1);
    }
    return u;
  }
}
