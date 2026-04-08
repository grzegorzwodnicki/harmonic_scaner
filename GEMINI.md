# Harmonic Pattern Scanner - Postęp Prac

## Zrealizowane Funkcjonalności

1.  **Integracja z API:**
    *   **Bybit (V5):** Obsługa kontraktów Futures (kategoria `linear`). Pobieranie 400 świec OHLCV.
    *   **Polygon:** Obsługa akcji US (Timeframes: 1H, 4H, 1D, 1W). Zaimplementowano mechanizm obsługi limitów zapytań (*rate limiting*).

2.  **Algorytmika:**
    *   **ZigZag:** Autorska implementacja (3%) do identyfikacji kluczowych szczytów i dołków.
    *   **Detekcja Harmoniczna:** Rozpoznawanie wzorców: Gartley, Bat, Butterfly, Crab, Deep Crab, Shark, Cypher.
    *   **Tolerancja Fibonacciego:** Zmienna `TOLERANCE` (0.07) dla lepszej wykrywalności w realnych warunkach.

3.  **Zaawansowane Filtrowanie Sygnałów:**
    *   **Filtr Inwalidacji (Stop Loss):** Formacja jest odrzucana, jeśli cena po uformowaniu punktu D przebije go o więcej niż **0.2%** (poziom zanegowania struktury).
    *   **Filtr Realizacji (Take Profit):** Formacja jest ukrywana, jeśli cena po uformowaniu punktu D osiągnęła już poziom **38.2% fali AD** (uznawana za „zużytą”).
    *   **Analiza Post-D:** Skrypt sprawdza każdą świecę od momentu powstania punktu D do teraz, aby upewnić się, że sygnał jest wciąż aktywny i atrakcyjny.

4.  **Optymalizacja i UX:**
    *   **Wielowątkowość:** Równoległe skanowanie setek tickerów.
    *   **Interaktywne Menu:** Wybór rynku (1. Crypto, 2. Stocks, 3. Oba).
    *   **Intuicyjny Kierunek:** 
        *   **Bullish:** D to dołek (oczekiwany wzrost).
        *   **Bearish:** D to szczyt (oczekiwany spadek).

## Instrukcja Obsługi

1.  **Konfiguracja:** Wstaw klucze API w sekcji `Configuration` w `harmonic_scanner.py`.
2.  **Pliki:** Skonfiguruj tickery w `crypto_bybit.txt` oraz `stock_us.txt`.
3.  **Uruchomienie:** `python harmonic_scanner.py`

## Status Projektu: **GOTOWY / ZOPTYMALIZOWANY**
