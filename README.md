# Elliott / EMA / MACD scanner v3.0.0

[Ελληνικός οδηγός έκδοσης 3.0 και αποτελέσματα](releases/v3.0.0.md)

Both Elliott directions are active on 1D and H4. Keep base policies in champion_macd_policy.json and the six independently editable opposite policies in elliott_opposite.json. Opposite directions are marked for observation: their aggregate historical returns were negative. Standalone H4 indications include hidden divergence, four-timeframe alignment, structural price breaks and the strict three-bar + EMA follow-up. Delivery uses the existing Telegram credentials. The app shows forward observations and combinations. No broker integration.

## Daily regular MACD divergence

The independent 1D observation compares the two most recent confirmed price highs or lows. A higher high with a lower MACD is bearish. A lower low with a higher MACD is bullish. Sample MACD (12, 26, 9) on each price extreme's own date, regardless of sign. The closing MACD/Signal cross confirms the preceding phase and starts the next. A touch alone does not count. Only the previous UTC date can trigger an alert in the daily run.

The alert carries both dates, prices and MACD readings, plus the confirmation date. The scanner records it with its own Telegram delivery key and can show simultaneous observations. Elliott, Hook and H4 hidden divergence keep their own rules. A divergence does not establish a wave count.

## Independent MACD Hook notifications

The scanner sends independent MACD Hook observations to the existing Telegram destination for H4, daily (1D) and weekly (1W) candles. The Elliott strategy remains separate. It runs on 1D and H4 with market-specific rules and stable delivery keys. No orders are placed.

The Hook detector uses MACD (12, 26, 9), three progressively smaller reductions in the gap to the signal line, a near-touch without crossing, and renewed separation. Detection is independent of Elliott, EMA alignment, and portfolio state. The independent historical replay had negative mean net returns across all three timeframes.

Daily opportunities use the previous UTC date. Weekly candles are labelled by the Sunday ending the week, with delivery on Monday UTC via the daily workflow. H4 notifications expire six hours after the labelled close. The dashboard can still show the last completed week. Confirmed deliveries are tracked by strategy, ticker, timeframe, bar and direction. There is one version notice via the daily workflow.

## Daily Elliott strategy

The production daily market-signal pipeline is `.github/workflows/hourly-scan.yml` (legacy filename, new implementation). It uses the original six rules plus their six opposite-side profiles. Historical v2 measurements do not apply to the combined release. It downloads completed daily OHLCV data and reconstructs causal wave and MACD features; no portfolio or broker execution. It uses the fixed 1,669-symbol universe from backtest run 48412895237, stored permanently as `official_universe.json`. No expired artifact dependency.

Daily at 05:07 UTC (07:07 Athens winter, 08:07 summer); manual dispatch supported. The old hourly H4/1D/1W crossover notification strategy is retired, not combined with the new tested strategy. Weekly context applies where the selected policy requires it. The final bar must be a new nonoverlapping setup; entry at next open is conditional on valid gap, risk, and positive stop/target. No simulated fill quoted as a real trade. Telegram messages use the existing bot/chat secrets, a versioned key, and persist sent state; no legacy alerts. Incomplete coverage fails rather than publishing a misleading snapshot.

The Streamlit dashboard reads only official snapshots. Deploy `app.py` from main. Historical backtest code and reports remain for reproducibility, not alternative production versions. Data may be delayed or unavailable. No investment advice or automatic trade execution.

## Official H4 extension
The same official scanner now also checks four-hour bars via `.github/workflows/official-h4-scan.yml`. Six markets and the same fixed universe and both directions; the daily and H4 snapshots and delivery histories remain separate. Yahoo Finance hourly history (up to 720 days) is aggregated into completed session-anchored equity bars, including shorter session-end candles, and UTC four-hour buckets for other assets. FX and commodity buckets may contain fewer hours at market breaks. Runs at four-hour UTC checkpoints and additional US session checkpoints; skips markets with no new expected close. Separate H4 snapshot and Telegram deduplication state; old crossover logic remains retired. Historical H4 metrics are separate retrospective measurements, not the daily five-year rate, and not a guarantee or independent forward validation. No orders.

### Telegram strategy coverage

All 28 active extensions use Telegram. Seven Hook variants also run on H4. The daily route includes weekly signals, standalone classic MACD divergence, structure and FX rules, setup breaks and EMA MATCH up to 0.10%. Friday EMA profiles are eligible on Saturday UTC. Sunday weekly extensions are eligible on Monday. EMA Warning, EMA Confirmed, standalone 8/21 cross and Mixed remain retired.

The daily job sends a single UTC-dated summary of the latest available snapshots, including zero counts. H4 uses the latest batch and cached Elliott candidates. Structure counts only age-zero observations. Individual feeds retain their own update times. A partial scan may undercount signals. Receipts persist per accepted chunk and are committed by the workflow. A crash before persistence or a lost Telegram acknowledgement can still cause repeat delivery.

## Ημερήσιες σύνοδοι κινητών — triple-v3

Το [έντυπο παραμέτρων](Emma%20Scanner/EMA-triple-v3-GR.pdf) αντικαθιστά τις προηγούμενες οδηγίες για συνόδους και απόσταση. Το EMA NEAR και η διπλή σύνοδος καταργήθηκαν. Το MATCH διατηρείται έως 0,10% του EMA21 σε 1D, Friday 1W και H4 UTC.

Ο διακόπτης synod καλύπτει δύο ανεξάρτητες συνόδους EMA8, EMA21 και SMA50 στο ημερήσιο. Το εύρος στο τελευταίο κλείσιμο είναι έως 1% του μέσου όρου των δύο ακραίων κινητών. Η τιμή επιτρέπεται να διαπερνά τους κινητούς. Ο SMA200 εμφανίζεται ενημερωτικά.

- Η 1.5 απαιτεί ίδια αυστηρή σειρά και μείωση και των τριών αποστάσεων μεταξύ των δύο τελευταίων κλεισιμάτων. LONG όταν ο SMA50 ανεβαίνει και οι δύο EMA πέφτουν προς αυτόν από πάνω. SHORT όταν ο SMA50 πέφτει και οι δύο EMA ανεβαίνουν προς αυτόν από κάτω. Επίπεδος κινητός, αντίθετη προς τον κανόνα κλίση ή ισότητα αποκλείει το σήμα. Η διάτρηση από την τιμή επιτρέπεται όσο τηρούνται οι κλίσεις και η σειρά.
- Η πλέξη (NEUTRAL) απαιτεί τουλάχιστον δύο αλλαγές σειράς στα τελευταία πέντε κλεισίματα, με συμμετοχή και των τριών. Κάθε μετάβαση μετρά το πολύ μία φορά. Η ισότητα διατηρεί την τελευταία γνωστή σειρά μέσα στο παράθυρο. Για κάθε κινητό η απόλυτη τιμή του μέσου όρου των δέκα ημερήσιων ποσοστιαίων μεταβολών του είναι έως 0,10%. Αντίθετες μεταβολές μπορούν να αλληλοαναιρεθούν.
- Κάθε παραλλαγή ειδοποιεί στην έναρξη του μοτίβου. Η πρώτη διάσπαση με κλείσιμο πάνω από το υψηλό ή κάτω από το χαμηλό του κεριού εντός πέντε συνεδριάσεων καταγράφεται χωριστά. Η συνάρτηση `ema_synod.replay(frame)` αναπαράγει τα αρχικά σήματα για ιστορικό έλεγχο χωρίς κανόνες συναλλαγών.

## Συσσωρεύσεις 1.8 και 1.9

[PDF παραμέτρων](Emma%20Scanner/EMA-Accumulation-18-19-GR.pdf)

Οι δύο ανεξάρτητες ημερήσιες στρατηγικές εφαρμόζονται σε όλες τις αγορές. Κάθε κλεισμένο κερί ελέγχεται χωριστά. Επιτρέπονται διασταυρώσεις και δεν απαιτείται αλλαγή σειράς.

Κοινά όρια
Το εύρος των κινητών που συμμετέχουν είναι έως 0,50% του μέσου όρου των δύο ακραίων τιμών τους. Για κάθε συμμετέχοντα κινητό η απόλυτη τιμή του μέσου όρου των τελευταίων 10 ημερήσιων ποσοστιαίων μεταβολών του είναι έως 0,10%. Αντίθετες μεταβολές μπορούν να αλληλοαναιρεθούν.

1.8 • Τρεις κινητοί
Συμμετέχουν EMA8, EMA21 και SMA50. Κλείσιμο πάνω από όλους δίνει LONG, κάτω από όλους SHORT και εντός του εύρους ή στα όρια NEUTRAL.

1.9 • Δύο κινητοί με φίλτρο SMA50
Το εύρος και οι κλίσεις αφορούν μόνο EMA8 και EMA21. LONG όταν το κλείσιμο είναι πάνω και από τους δύο και ο SMA50 κάτω και από τους δύο. SHORT στην αντίστροφη διάταξη. Κλείσιμο εντός του εύρους των EMA ή στα όριά του δίνει NEUTRAL εφόσον ο SMA50 είναι αυστηρά έξω από το εύρος. Σε κάθε άλλη περίπτωση δεν δίνεται σήμα 1.9.

Παρακολούθηση και ιστορικό
Οι διακόπτες accumulation_18 και accumulation_19 ελέγχουν χωριστά τις στρατηγικές. Το dashboard προσφέρει εξαγωγή CSV. Το Telegram ομαδοποιεί ανά στρατηγική και κατεύθυνση για το προηγούμενο ημερολογιακό κλείσιμο UTC. Σε διαδοχικά έγκυρα κλεισίματα επιτρέπεται νέο σήμα. Η ημερήσια αναφορά μετρά τα αποτελέσματα της τελευταίας σάρωσης. Η accumulation.replay αναπαράγει τα σήματα σε κλεισμένα ημερήσια κεριά χωρίς υπόθεση εκτέλεσης συναλλαγών.

## 1.7 Διασπάσεις μετά από συσσώρευση

[PDF κανόνων 1.7](Emma%20Scanner/EMA-Breakout-17-GR.pdf)

Η ημερήσια 1.7 παρακολουθεί πλέον και τα υπάρχοντα σήματα 1.8 και 1.9, επιπλέον των 1.5 και 1.6. Οι παράμετροι και οι ειδοποιήσεις των αρχικών στρατηγικών παραμένουν ίδιες.

Πρώτη διάσπαση σε πέντε συνεδριάσεις
Για κάθε αρχικό κερί παρακολουθούμε χωριστά τις επόμενες πέντε συνεδριάσεις. Το πρώτο κλείσιμο πάνω από το υψηλό δίνει LONG και το πρώτο κάτω από το χαμηλό δίνει SHORT. Η κατεύθυνση εξαρτάται από τη διάσπαση, ακόμη και αν η αρχική ένδειξη ήταν αντίθετη ή ουδέτερη. Ισότητα και ενδοσυνεδριακή υπέρβαση χωρίς κλείσιμο εκτός ορίων δεν αρκούν.

Ειδοποιήσεις
Κάθε αρχικό κερί δίνει το πολύ μία διάσπαση. Για κάθε μία από τις 1.8 και 1.9, οι ταυτόχρονες διασπάσεις του ίδιου συμβόλου προς την ίδια κατεύθυνση συγκεντρώνονται σε μία εγγραφή με όλες τις ημερομηνίες και τα αντίστοιχα επίπεδα. Η αναφορά και το CSV μετρούν αυτές τις εγγραφές. Ισχύει το ημερήσιο χρονικό φίλτρο του Telegram.

Ιστορικός έλεγχος JHHY
Στις 13/11/2026 το προσαρμοσμένο κλείσιμο 24,4525 ήταν κάτω από το χαμηλό 24,4575 της 12/11. Η 1.7 έδωσε SHORT από 1.8 και 1.9. Το κερί της 31/08/2026 δεν έδωσε διάσπαση εντός πέντε συνεδριάσεων. Ο έλεγχος έγινε με αποθηκευμένες τιμές Yahoo και τη συνάρτηση setup_breakouts.accumulation_breakouts σε κάθε διαδοχικό κλείσιμο.

## 2.1 και 2.2 • Bullish και Bearish Continuation

[PDF κανόνων Continuation](Emma%20Scanner/EMA-Continuation-GR.pdf)

Ημερήσια προσαρμοσμένα κεριά, σε όλες τις αγορές. Οι διακόπτες bullish_continuation και bearish_continuation παραμένουν ενεργοί. Οι παλιές διασταυρώσεις αντικαταστάθηκαν από συνέχιση με διατήρηση σειράς.

Διόρθωση και διατήρηση τάσης
LONG με EMA8 > EMA21 > SMA50 και SHORT με EMA8 < EMA21 < SMA50 από το κλείσιμο πριν από τη διόρθωση έως την επιβεβαίωση. Ισότητα ή αναστροφή της σειράς ακυρώνει το μοτίβο. Ο έλεγχος γίνεται στα κλεισίματα.
Η διόρθωση ξεκινά όταν το κλείσιμο επιστρέφει από την πλευρά της τάσης στον EMA8 ή τον ξεπερνά αντίθετα. Σε νέα τέτοια επιστροφή η μέτρηση ξεκινά ξανά. Πριν από την επιβεβαίωση απαιτείται μείωση του χάσματος EMA8/21 και τουλάχιστον ένα χαμηλό έως 2% πάνω από τον SMA50 για LONG ή υψηλό έως 2% κάτω για SHORT. Επιτρέπεται η τιμή να περάσει και να κλείσει πέρα από τον SMA50 χωρίς πρόσθετο όριο βάθους.

Πρώτη επιβεβαίωση μέσα στις επόμενες 10 συνεδριάσεις
Οι EMA8 και EMA21 κινούνται και οι δύο προς την τάση, η απόστασή τους μεγαλώνει και η τιμή κλείνει πάνω από τον EMA8 για LONG ή κάτω για SHORT. Ο SMA50 βρίσκεται πάνω από τον SMA200 και ανεβαίνει έναντι πέντε συνεδριάσεων πριν για LONG. Για SHORT ισχύουν τα αντίστροφα.
Το ιστόγραμμα MACD 12/26/9 με Signal EMA9 αυξάνεται επί τρεις διαδοχικές μεταβολές για LONG ή μειώνεται για SHORT. Δεν απαιτείται πέρασμα του μηδενός. Η αξιολόγηση της ορμής βασίζεται στη μεταβολή του ιστογράμματος.

Παρακολούθηση
Ακύρωση σε κλείσιμο κάτω από το χαμηλότερο χαμηλό των προηγούμενων 10 κεριών για LONG ή πάνω από το υψηλότερο υψηλό για SHORT. Το Telegram ειδοποιεί στο τελευταίο ολοκληρωμένο κερί. Η ιστορική αναπαραγωγή και η σάρωση χρησιμοποιούν την ίδια συνάρτηση daily_context.continuations.

### 2.4 Wave 3 • 1D

[Κανόνες](releases/wave3-daily.md) · [PDF](Emma%20Scanner/EMA-Wave3-Daily-GR.pdf) · [20 γραφήματα](releases/wave3-pilot.pdf) · [Πενταετία](releases/wave3-5y/summary.csv)

Οι τρεις ειδοποιήσεις είναι οι `wave3_early`, `wave3_breakout`, `wave3_confirmed`. Στα διαγράμματα η πορτοκαλί τελεία δείχνει τη διάσπαση. Πράσινο EMA8, μπλε EMA21, κόκκινο SMA50. Για επανάληψη με προσαρμοσμένα ημερήσια OHLC σε CSV ανά σύμβολο εκτέλεσε `python wave3_study.py CACHE_DIR OUTPUT_DIR`. Το `--pilot` περιλαμβάνει επιπλέον το παράδειγμα PEP του 2019.

### Wave Degree • πολυχρονικές ενδείξεις στο ημερήσιο κλείσιμο

[Κανόνες](releases/degree.md) · [PDF με διάγραμμα PEP και αποτελέσματα](Emma%20Scanner/EMA-Wave-Degree-GR.pdf) · [Σήματα πενταετίας](releases/degree-5y/events.csv) · [Κάλυψη](releases/degree-5y/coverage.csv) · [Μέσοι όροι](releases/degree-5y/summary.csv) · [Διάμεσοι](releases/degree-5y/medians.csv)

Για αναπαραγωγή με προσαρμοσμένα ημερήσια OHLC χρησιμοποίησε `python wave3_study.py CACHE_DIR OUTPUT_DIR --degree`. Με `--pilot` ελέγχονται 20 μετοχές μαζί με την περίοδο αναφοράς PEP. Τα σήματα `degree_3_start`, `degree_3_of_3`, `degree_5_start` και `degree_5_exhaustion` είναι ανεξάρτητα από την 2.4. Η εξάντληση αναφέρεται με την κατεύθυνση της πιθανής αναστροφής.

### 2.5 • Αυτόνομο MACD Hook σε 1M, 1W, 1D και H4

[Κανόνες](releases/hook25.md) · [PDF και διάγραμμα Intel](Emma%20Scanner/EMA-Hook-25-GR.pdf) · [Έλεγχος PNW και INTC](releases/hook25-check.csv) · [Πενταετής έλεγχος](releases/hook25-5y.csv)

Οι ενδείξεις `macd25_approach`, `macd25_hook`, `macd25_breakout` αντικαθιστούν την παλαιότερη συνδυαστική 2.5. Η διαφωνία και οι κινητοί καταγράφονται προαιρετικά. Η μελέτη 25/12/2021–24/12/2026 χρησιμοποιεί προσαρμοσμένα OHLC, είσοδο στο επόμενο άνοιγμα, έξοδο στο κλείσιμο 5/10/20/60 συνεδριάσεων και κόστος 0,20%. Οι διάμεσοι είναι δεκαδικές αποδόσεις ανά ένδειξη με διαθέσιμη έκβαση. Τα σήματα επικαλύπτονται και δεν αποτελούν προσομοίωση χαρτοφυλακίου.

Αναπαραγωγή με `python hook25_study.py CACHE_DIR OUTPUT.csv` και αρχεία SYMBOL.csv με ημερομηνίες YYYY-MM-DD. Για 6 από τα 1.669 σύμβολα έλειπε αρχείο. Η διάρκεια του ιστορικού διαφέρει ανά σύμβολο.

[Έλεγχος τεσσάρων πλαισίων](releases/hook25-frames/summary.csv) · [Κάλυψη](releases/hook25-frames/coverage.csv) · [Intel](releases/hook25-frames/intel.csv)

Επανάληψη με `python hook25_frames_study.py CACHE_DIR OUTPUT_DIR` και υποφακέλους `1d`, `hours`. Οι ορίζοντες μετρώνται σε κεριά κάθε πλαισίου. Οι εβδομάδες σημειώνονται την Κυριακή, οι μήνες στο ημερολογιακό τέλος. Χρησιμοποιούνται μόνο κλεισμένες περίοδοι. Το H4 έχει συντομότερο διαθέσιμο ιστορικό. Κενό πεδίο σημαίνει ότι δεν υπήρξαν μετρήσιμες εκβάσεις.

### ROBLOX 2.6 και 2.7
[Παράμετροι και στάδια Telegram](Emma%20Scanner/Roblox-26-GR.md) · [PDF](Emma%20Scanner/Roblox-26-GR.pdf).
Daily LONG/SHORT with a closed weekly MACD cycle. Independent closed-week and closed-month scans use their own MACD cycles (roblox_1W and roblox_1M). The 2.7 view adds RSI evidence to the same signals and trades.

## Ενότητες 3–5 • system-v1

[Μεταφερόμενες προδιαγραφές και αποφάσεις](SYSTEM_SPECIFICATIONS.md) · [PDF παραμέτρων](Emma%20Scanner/System-3-5-GR.pdf) · [Κατάσταση υλοποίησης](SYSTEM_STATUS.md)

Οι νέοι διακόπτες είναι confluence, squeeze_cycle, squeeze_1W, squeeze_1M και elliott_phases. Οι ενδείξεις εμφανίζονται στις ημερήσιες και H4 σαρώσεις, στην ενότητα Confluence • Squeeze • Elliott phases του dashboard και στο CSV. Το system_book κρατά τα τελευταία πραγματικά κεριά και τις ψήφους ανά σύμβολο και πλαίσιο. Το system_events περιέχει τις μεταβολές, ενώ το system_active τις ενεργές συμπτώσεις. Η πρώτη σάρωση ξεκινά την καταγραφή ψήφων. Δεν υποθέτουμε ότι υπήρξαν σήματα σε μη διαθέσιμες σαρώσεις.

Ιστορική μελέτη με κλεισμένα OHLC ανά πλαίσιο σε αύξουσα χρονική σειρά, χωρίς εκτέλεση εντολών. Το independent_votes δέχεται επιπλέον ψήφους ανά ετικέτα κεριού, ως λίστες τριάδων (οικογένεια, κατεύθυνση, στάδιο). Η μελέτη χρησιμοποιεί τις υφιστάμενες διάρκειες και το κόστος του backtest. Τα πεδία net αφορούν μόνο υποθετικές εκβάσεις από το επόμενο άνοιγμα.

```python
import pandas as pd
from backtest import system_replay
prices = pd.read_csv("OHLC.csv", index_col=0, parse_dates=True)
pd.DataFrame(system_replay(prices, "1D")).to_csv("system-v1-1D.csv", index=False)
```

Η backtest.confluence_replay δέχεται χρονολογικά ταξινομημένες πεντάδες (χρόνος γνώσης UTC, σύμβολο, πλαίσιο, ετικέτα κλεισίματος, ψήφοι). Περιλαμβάνονται τα κλεισίματα χωρίς σήματα με κενή λίστα. Τα ταυτόχρονα κλεισίματα αξιολογούνται μαζί πριν υπολογιστεί η πολυχρονική σύμπτωση.
