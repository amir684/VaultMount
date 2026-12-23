# VaultMount

פותח על ידי אמיר יהוד (Amir Yahud), מפתח תוכנה.

ממשק מינימלי לווינדוס שפותח כספת Cryptomator כאות כונן רגילה. חלון אחד: תיקיית כספת, אות כונן, סיסמה, כפתור. אחרי הפתיחה האפליקציה יושבת במגש המערכת.

מתחת למכסה המנוע רץ `cryptomator-cli` הרשמי (Java, מצורף), שמעלה את הכונן דרך WinFsp. האפליקציה לא נוגעת בהצפנה בעצמה.

## דרישות
- Windows 10/11
- WinFsp מותקן (מגיע עם המתקין של Cryptomator, או מ-https://winfsp.dev)
- כספת קיימת, או יצירת כספת חדשה בטאב "New vault".

## שימוש
`dist\VaultMount\VaultMount.exe` חייב לשבת ליד התיקייה `cryptomator-cli` ו-`_internal` (כפי שנמצא ב-`dist\VaultMount`). מריצים, בוחרים תיקיית כספת, אות כונן וסיסמה, ולוחצים Unlock.

### טאב "New vault"
יוצר כספת Cryptomator חדשה וריקה (פורמט 8, SIV_GCM) שגם האפליקציות הרשמיות פותחות. בוחרים תיקיית אב, שם לכספת, סיסמה (8 תווים לפחות) ו-Create. אחרי היצירה הטאב Unlock כבר מצביע על הכספת החדשה. היצירה נעשית ב-`app/vaultformat.py` (scrypt, AES Key Wrap, JWT HS256, AES-SIV לשם תיקיית השורש). כל קריאה וכתיבה אחר כך נעשית רק דרך cryptomator-cli. אין שחזור סיסמה: לשמור את הסיסמה ועותק של `masterkey.cryptomator`.

אפשרויות בחלון:
- **Remember password**: הסיסמה נשמרת ב-Windows Credential Manager של המשתמש (לא בקובץ).
- **Unlock automatically when the app starts**: דורש סיסמה שמורה.
- **Open the drive in Explorer after unlocking**
- **Start with Windows**: יוצר קיצור דרך בתיקיית Startup.
- **Lock after N minutes without keyboard or mouse activity**: נעילה אוטומטית אחרי חוסר פעילות (ברירת מחדל 15 דקות).
- **Lock when Windows is locked or goes to sleep**: נעילה אוטומטית בנעילת מסך (Win+L) ובכניסה לשינה.

סגירת החלון כשהכונן פתוח רק מסתירה אותו למגש. נעילה ויציאה דרך תפריט ימני על האייקון במגש.

פרמטרים אופציונליים בשורת הפקודה:
```
VaultMount.exe --vault "D:\MyVault" --letter V --auto --password-env VAULT_PW
VaultMount.exe --create-vault "D:\NewVault" --password-env VAULT_PW     (יוצר כספת ויוצא, קוד יציאה 0 = הצלחה)
```

ההגדרות נשמרות ב-`config.json` ליד ה-exe אם הקובץ קיים ושם ניתן לכתוב (מצב פורטבל, זה המצב שבו התיקייה נבנית), אחרת ב-`%APPDATA%\VaultMount\config.json`.

## שימוש פורטבלי מכונן חיצוני
שים את תיקיית `VaultMount` ליד תיקיית הכספת על אותו כונן:
```
E:\
├── VaultMount\        (VaultMount.exe, _internal, cryptomator-cli, config.json)
└── MyVault\           (vault.cryptomator, masterkey.cryptomator, d\)
```
לחיצה כפולה על `VaultMount.exe` בכל מחשב: הכספת שליד מזוהה לבד, מקלידים סיסמה, Unlock. נתיב יחסי בהגדרות (למשל `..\MyVault`) עובד גם כשאות הכונן משתנה.

במחשב שאין בו WinFsp האפליקציה עוברת לבד למצב WebDAV, שלא דורש התקנה של כלום. הוא איטי יותר, ובווינדוס שלא נגעו בו יש מגבלה של כ-47MB לקובץ (ערך `FileSizeLimitInBytes` של שירות WebClient; המתקין של Cryptomator מבטל אותה). התקנה חד פעמית של WinFsp (2MB, דורשת מנהל) נותנת מהירות מלאה. אפשר לכפות מצב דרך `"mounter": "winfsp"` או `"webdav"` ב-config.json.

במחשב זר ווינדוס יציג אזהרת SmartScreen כי ה-exe לא חתום: "More info" ואז "Run anyway". ואל תסמן "Remember password" במחשב שאינו שלך, כי הסיסמה נשמרת בחשבון המשתמש של אותו מחשב.

## איך זה עובד
1. מריץ את `cryptomator-cli.exe unlock --password:stdin --mounter=...WinFspMountProvider --mountPoint=X:` ומזרים לו את הסיסמה דרך stdin, כך שהיא לא מופיעה בשורת הפקודה.
2. ממתין שהאות תופיע (בדרך כלל תוך 2 שניות). אם התהליך יוצא לפני כן, מציג את השגיאה (סיסמה שגויה וכו').
3. נעילה: שולח Ctrl+C לקונסולה הנסתרת של ה-CLI (דרך תהליך עזר, `VaultMount.exe --ctrlc PID`), ממתין שהכונן ייעלם, ואז סוגר את עץ התהליכים. ה-CLI מנתק נקי אבל לא תמיד יוצא בעצמו.
4. חלון נסתר מאזין להודעות WM_WTSSESSION_CHANGE ו-WM_POWERBROADCAST של ווינדוס (נעילת מסך, שינה), וה-watchdog בודק את זמן חוסר הפעילות דרך GetLastInputInfo.
5. האפליקציה מכניסה את עצמה ל-Job Object עם kill-on-close, כך שאם היא קורסת או נסגרת בכוח, ה-CLI נסגר איתה והכונן לא נשאר תלוי. WinFsp מנקה את הכונן אוטומטית כשהתהליך מת.

## אבטחה בקצרה
- הסיסמה עוברת ל-CLI דרך stdin בלבד, לא נכתבת לדיסק ולא לקובץ ההגדרות. אם מסמנים "Remember password" היא נשמרת ב-Windows Credential Manager (DPAPI, לפי משתמש).
- ההצפנה עצמה היא קוד Cryptomator ללא שינוי. המעטפת רק מריצה אותו.
- `cryptomator-cli-0.7.1-win-x64.zip` אומת מול החתימה הרשמית: מפתח GPG `5811 7AFA 1F85 B3EE C154 677D 615D 449F E6E6 A235` (Cryptobot <releases@cryptomator.org>), כפי שמפורסם ב-https://docs.cryptomator.org/security/verify-installers/ . הקבצים ב-`cli/` ו-`dist/` זהים בייט לבייט לתוכן ה-zip החתום (170 קבצים, SHA-256).
- `--password-env` מיועד לבדיקות בלבד. משתני סביבה גלויים לתהליכים אחרים של אותו משתמש.
- מה שחסר לעומת האפליקציה הרשמית: ה-exe לא חתום דיגיטלית, ואין עדכון אוטומטי של ה-CLI (מחליפים את התיקייה ידנית ומאמתים חתימה).

## בנייה מחדש
```
pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File build.ps1
```
`build.ps1` מוריד ומאמת את cryptomator-cli לבד אם התיקייה `cli\` חסרה (דרך `tools\get-cli.ps1`, שמאמת חתימת GPG מול המפתח הרשמי; דורש gpg, שמגיע עם Git for Windows).

בדיקה מקצה לקצה (יוצרת כספת זמנית, פותחת ונועלת בשני המצבים):
```
python tests\e2e_test.py
```

## מבנה הריפו
- `app/vaultmount.py` - האפליקציה (ממשק, הרצת CLI, נעילה, מגש)
- `app/vaultformat.py` - יצירת כספת חדשה בפורמט Cryptomator 8
- `app/make_icon.py` - יוצר את האייקון
- `tools/get-cli.ps1` - הורדה ואימות של cryptomator-cli
- `tests/e2e_test.py` - בדיקה מקצה לקצה
- `build.ps1`, `requirements.txt`, `LICENSE` (GPL-3.0)
- לא בריפו (ב-.gitignore): `cli/`, `dist/`, `build/`, כספות בדיקה

## רישוי
הקוד כאן משוחרר תחת GPL-3.0 (קובץ `LICENSE`). cryptomator-cli, cryptofs ו-cryptolib הם GPLv3/AGPLv3, ולכן תוכנה שמופצת יחד איתם חייבת להיות תחת רישיון תואם ולצרף את קוד המקור.
