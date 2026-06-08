# Pandemic Resilience System (PRS) - Οδηγός Εγκατάστασης

Αυτός ο οδηγός περιγράφει αναλυτικά τα βήματα για την εγκατάσταση του Pandemic Resilience System (PRS) σε έναν νέο υπολογιστή. Παρέχονται οδηγίες τόσο για την αυτόματη εγκατάσταση με χρήση του script όσο και για τη χειροκίνητη εγκατάσταση.

## Περιεχόμενα
- [Προαπαιτούμενα](#προαπαιτούμενα)
- [Αυτόματη Εγκατάσταση](#αυτόματη-εγκατάσταση)
- [Χειροκίνητη Εγκατάσταση](#χειροκίνητη-εγκατάσταση)
- [Ρυθμίσεις Συστήματος](#ρυθμίσεις-συστήματος)
- [Αντιμετώπιση Προβλημάτων](#αντιμετώπιση-προβλημάτων)

## Προαπαιτούμενα

Πριν ξεκινήσετε την εγκατάσταση, βεβαιωθείτε ότι έχετε τα εξής:

1. **Python 3.8+**: Απαιτείται Python έκδοση 3.8 ή νεότερη (συμπεριλαμβανομένης της Python 3.13)
   - Κατεβάστε από την [επίσημη ιστοσελίδα της Python](https://www.python.org/downloads/)
   - Βεβαιωθείτε ότι επιλέγετε "Add Python to PATH" κατά την εγκατάσταση
   - Το script εγκατάστασης θα αναζητήσει αυτόματα την εντολή Python (`python`, `python3` ή `py`)

2. **Git** (προαιρετικό): Χρήσιμο αν θέλετε να κάνετε clone το repository
   - Κατεβάστε από την [επίσημη ιστοσελίδα του Git](https://git-scm.com/downloads)

3. **Επαρκή δικαιώματα διαχειριστή** στον υπολογιστή σας

## Αυτόματη Εγκατάσταση

Το PRS συνοδεύεται από ένα αυτοματοποιημένο script εγκατάστασης που αναλαμβάνει όλη τη διαδικασία για εσάς.

### Βήμα 1: Προετοιμασία

1. Αποσυμπιέστε το αρχείο ZIP του PRS σε μια τοποθεσία της επιλογής σας (π.χ., `C:\ergasies\data-driven\`)
2. Ανοίξτε το PowerShell με δικαιώματα διαχειριστή
   - Κάντε δεξί κλικ στο εικονίδιο του PowerShell και επιλέξτε "Run as Administrator" (Εκτέλεση ως διαχειριστής)

### Βήμα 2: Ρύθμιση της πολιτικής εκτέλεσης PowerShell

Εκτελέστε την παρακάτω εντολή για να επιτρέψετε την εκτέλεση του script:

```powershell
Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process
```

### Βήμα 3: Μετάβαση στον φάκελο του έργου

```powershell
cd C:\path\to\extracted\prs
```

Αντικαταστήστε το `C:\path\to\extracted\prs` με την πραγματική διαδρομή όπου αποσυμπιέσατε τα αρχεία.

### Βήμα 4: Εκτέλεση του script εγκατάστασης

```powershell
.\setup_prs.ps1
```

Το script θα εκτελέσει αυτόματα τα εξής:

1. Έλεγχο της εγκατάστασης Python
2. Δημιουργία και ενεργοποίηση του virtual environment
3. Εγκατάσταση όλων των απαιτούμενων πακέτων
4. Προετοιμασία της βάσης δεδομένων (migrations)
5. Δημιουργία των προκαθορισμένων ρόλων και του αρχικού superuser
6. Συλλογή των στατικών αρχείων
7. Δημιουργία script εκκίνησης του server
8. Προαιρετική εκκίνηση του server

### Βήμα 5: Πρόσβαση στο σύστημα

Μετά την ολοκλήρωση της εγκατάστασης, μπορείτε να προσπελάσετε το σύστημα από τον περιηγητή στη διεύθυνση:

```
http://127.0.0.1:8080
```

Μπορείτε να συνδεθείτε με τον αρχικό λογαριασμό διαχειριστή:
- **Email**: admin@example.com
- **Password**: Admin123!

> **ΣΗΜΑΝΤΙΚΟ**: Αλλάξτε άμεσα τον κωδικό πρόσβασης μετά την πρώτη σύνδεση για λόγους ασφαλείας.

## Χειροκίνητη Εγκατάσταση

Αν προτιμάτε ή αν η αυτόματη εγκατάσταση αποτύχει, μπορείτε να ακολουθήσετε τα παρακάτω βήματα για χειροκίνητη εγκατάσταση.

### Βήμα 1: Δημιουργία και ενεργοποίηση του virtual environment

```powershell
# Δημιουργία του virtual environment
python -m venv venv

# Ενεργοποίηση στο PowerShell
.\venv\Scripts\Activate.ps1

# Εναλλακτικά, σε Command Prompt
# .\venv\Scripts\activate.bat
```

### Βήμα 2: Εγκατάσταση των εξαρτήσεων

```powershell
pip install -r requirements.txt
```

### Βήμα 3: Προετοιμασία της βάσης δεδομένων

```powershell
python manage.py makemigrations
python manage.py migrate
```

### Βήμα 4: Δημιουργία των ρόλων και του αρχικού superuser

```powershell
# Εκτέλεση του script δημιουργίας ρόλων και superuser
python create_admin.py

# Εναλλακτικά, δημιουργία superuser με το Django command
# python manage.py createsuperuser
```

### Βήμα 5: Συλλογή των στατικών αρχείων

```powershell
python manage.py collectstatic --noinput
```

### Βήμα 6: Εκκίνηση του server

```powershell
python manage.py runserver 8080
```

## Ρυθμίσεις Συστήματος

### Αρχείο Περιβάλλοντος (.env)

Για προχωρημένες ρυθμίσεις, μπορείτε να δημιουργήσετε ένα αρχείο `.env` στον ριζικό φάκελο του έργου:

```
DEBUG=True
SECRET_KEY=your_secret_key_here
DB_ENGINE=django.db.backends.sqlite3
DB_NAME=db.sqlite3
ALLOWED_HOSTS=localhost,127.0.0.1
```

### Μετάβαση σε παραγωγική βάση δεδομένων

Για παραγωγικά περιβάλλοντα, συνιστάται η χρήση PostgreSQL αντί της προεπιλεγμένης SQLite:

1. Εγκαταστήστε την PostgreSQL
2. Δημιουργήστε τη βάση δεδομένων και τον χρήστη
3. Τροποποιήστε το αρχείο `.env`:

```
DB_ENGINE=django.db.backends.postgresql
DB_NAME=prs_database
DB_USER=prs_user
DB_PASSWORD=your_secure_password
DB_HOST=localhost
DB_PORT=5432
```

## Αντιμετώπιση Προβλημάτων

### Πρόβλημα: Error στο django.setup()

**Λύση**: Βεβαιωθείτε ότι βρίσκεστε στον ριζικό φάκελο του έργου όταν εκτελείτε το script.

### Πρόβλημα: Σφάλμα "NOT NULL constraint failed: users_user.role_id"

**Λύση**: Αυτό συμβαίνει αν δημιουργήσετε έναν superuser πριν από τους ρόλους. Εκτελέστε το `python create_admin.py` που αναλαμβάνει τη σωστή σειρά δημιουργίας.

### Πρόβλημα: Template errors (TemplateSyntaxError)

**Λύση**: Βεβαιωθείτε ότι έχετε συλλέξει τα στατικά αρχεία με το `python manage.py collectstatic`.

### Πρόβλημα: Δεν μπορείτε να συνδεθείτε με τον αρχικό superuser

**Λύση**: Δοκιμάστε να δημιουργήσετε έναν νέο superuser:

```powershell
python manage.py createsuperuser
```

### Πρόβλημα: Το script αναφέρει ότι η Python δεν είναι εγκατεστημένη ενώ έχετε Python 3.13

**Λύση**: Ελέγξτε τις εντολές που χρησιμοποιείτε για το Python:

1. Δοκιμάστε να εκτελέσετε διαφορετικές εντολές στο PowerShell:
   ```powershell
   python --version
   python3 --version
   py --version
   ```

2. Βεβαιωθείτε ότι η εντολή που λειτουργεί έχει προστεθεί στο PATH του συστήματος

3. Το ενημερωμένο script θα προσπαθήσει αυτόματα να χρησιμοποιήσει μία από τις παραπάνω εντολές

### Πρόβλημα: Σφάλμα "Fatal error in launcher" κατά την εγκατάσταση των εξαρτήσεων

**Λύση**: Το πρόβλημα οφείλεται σε ασυμβατότητα μεταξύ των διαδρομών του Python και του pip. Δοκιμάστε μία από τις ακόλουθες λύσεις:

1. **Χρησιμοποιήστε την εντολή Python αντί του pip**:
   ```powershell
   python -m pip install -r requirements.txt
   # ή 
   python3 -m pip install -r requirements.txt
   ```

2. **Επαναδημιουργήστε το virtual environment**:
   ```powershell
   # 1. Απενεργοποιήστε το τρέχον virtual environment
   deactivate
   
   # 2. Διαγράψτε τον φάκελο venv
   Remove-Item -Recurse -Force venv
   
   # 3. Δημιουργήστε νέο virtual environment
   python3 -m venv venv
   
   # 4. Ενεργοποιήστε το
   .\venv\Scripts\Activate.ps1
   
   # 5. Εγκαταστήστε τις εξαρτήσεις
   python -m pip install -r requirements.txt
   ```

## Επικοινωνία & Υποστήριξη

Για οποιαδήποτε ερώτηση ή πρόβλημα κατά την εγκατάσταση, παρακαλούμε επικοινωνήστε με την ομάδα υποστήριξης του PRS στο support@prs-system.example.com.

---

Καλή επιτυχία με την εγκατάσταση και χρήση του Pandemic Resilience System!
