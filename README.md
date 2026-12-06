# FantaCeccotti 2026/2027 - Calcolatore Automatico

Web app in Python (Streamlit) per calcolare automaticamente le giornate della lega FantaCeccotti.

## Funzionalita
- **Motore di calcolo (`rules.py`)**: implementa tutte le regole ufficiali (bonus/malus, casi S.V., massimo 3 sostituzioni, riserve d'ufficio, 4 modificatori, fattore campo +2, fasce gol, scarto minimo di 3 punti e regola sotto 59).
- **Scraper Fantapiu3 (`scraper.py`)**: scarica i voti Gazzetta dello Sport (FSA Milano) direttamente dalla pagina web con normalizzazione nomi e fuzzy matching.
- **Lettura screenshot (`screenshot_parser.py`)**: estrae automaticamente titolari e panchine dallo screenshot di fmsReVo tramite Gemini API.
- **Interfaccia interattiva (`app.py`)**: permette anche di modificare voti e bonus live durante le partite in corso.

## Installazione e avvio
1. Assicurati di avere Python 3.10+ installato.
2. Estrai lo ZIP e apri il terminale nella cartella `fantaceccotti_app`.
3. Installa le dipendenze:
   ```bash
   pip install -r requirements.txt
   ```
4. Verifica il motore di calcolo con il test della 9a giornata:
   ```bash
   python test_giornata9.py
   ```
5. Avvia la web app:
   ```bash
   streamlit run app.py
   ```
