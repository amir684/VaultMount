# VaultMount

**פתיחת כספת Cryptomator כאות כונן רגילה בווינדוס. חלון אחד, סיסמה, כונן.**

[English](README.md)

VaultMount היא מעטפת קטנה וניידת מעל המנוע הרשמי והפתוח של [Cryptomator](https://cryptomator.org).
היא לא מממשת הצפנה משלה: `cryptomator-cli` הרשמי (מצורף, מאומת בחתימת GPG) מפענח את הכספת ומעלה אותה
ככונן דרך WinFsp. VaultMount מוסיפה את החלק שאנשים באמת נוגעים בו:

- חלון אחד: תיקיית כספת, אות כונן, סיסמה, **Unlock**
- הכספת מופיעה ככונן רגיל (`V:`), האפליקציה יושבת במגש המערכת
- נעילה אוטומטית אחרי N דקות ללא פעילות, ב-Win+L, בכניסה לשינה, וכשהכונן של הכספת נשלף
- זכירת סיסמה ב-Windows Credential Manager, פתיחה בהפעלה, הפעלה עם ווינדוס
- פורטבלי: ההגדרות נוסעות ב-`config.json` ליד ה-exe, נתיבי כספת יחסיים, זיהוי כספת שיושבת ליד האפליקציה,
  ומצב WebDAV כגיבוי כשאין WinFsp במחשב
- יצירת כספות חדשות (פורמט 8, תואם במלואו), מפתחות שחזור תואמי Cryptomator, שינוי ואיפוס סיסמה
- ממשק באנגלית ובעברית

פותח על ידי אמיר יהוד (Amir Yahud), מפתח תוכנה.

## התקנה ושימוש

1. הורד את ה-zip הפורטבלי מ-Releases וחלץ לכל מקום (גם כונן חיצוני).
2. התקן [WinFsp](https://winfsp.dev) פעם אחת (2MB, דורש מנהל). בלעדיו VaultMount עובדת במצב WebDAV,
   שאיטי יותר ומוגבל לקבצים של כ-47MB בווינדוס שלא נגעו בו.
3. הרץ `VaultMount.exe`, בחר את תיקיית הכספת (או צור אחת בטאב *New vault*), הקלד סיסמה, Unlock.

מבנה פורטבלי שעובד בכל מחשב בלי הגדרות:

```
E:\
├── VaultMount\     VaultMount.exe, _internal, cryptomator-cli, config.json
└── MyVault\        vault.cryptomator, masterkey.cryptomator, d\
```

הכספת שליד תיקיית האפליקציה מזוהה לבד.

שורת פקודה:

```
VaultMount.exe --vault "D:\MyVault" --letter V --auto --password-env VAULT_PW
VaultMount.exe --create-vault "D:\NewVault" --password-env VAULT_PW     (קוד יציאה 0 = נוצרה)
```

`--password-env` מיועד לסקריפטים ולבדיקות בלבד. משתני סביבה גלויים לתהליכים אחרים של אותו משתמש.

## אבטחה

ראה [SECURITY.md](SECURITY.md) למודל האיומים ולאופן הטיפול בסיסמה. בקצרה: הסיסמה עוברת ל-cryptomator-cli
דרך stdin, לא דרך שורת פקודה ולא דרך קובץ. ההצפנה היא של Cryptomator, ללא שינוי. ה-CLI המצורף מאומת מול
מפתח החתימה הרשמי של Cryptomator.

## בנייה מהמקור

```
pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File build.ps1      # מוריד ומאמת את cryptomator-cli, בונה את dist\VaultMount\
python tests\test_vaultformat.py                        # בדיקות יחידה (בלי מאונט)
python tests\e2e_test.py                                # יוצר כספת ופותח אותה דרך cryptomator-cli בשני המצבים
```

הרצה מהמקור: `python app\main.py`. ראה [CONTRIBUTING.md](CONTRIBUTING.md).

## מבנה הריפו

| נתיב | מה |
|---|---|
| `app/main.py` | נקודת כניסה ושורת פקודה |
| `app/vaultmount/ui.py` | החלון: Unlock / New vault / Tools / About, מגש, watchdog |
| `app/vaultmount/mount.py` | הרצת cryptomator-cli, פתיחה ונעילה, תרגום שגיאות |
| `app/vaultmount/winapi.py` | Job object, שליחת Ctrl+C, זמן חוסר פעילות, אירועי session/power/device, כוננים |
| `app/vaultmount/vaultformat.py` | יצירת כספות, קובץ מפתח, שינוי ואיפוס סיסמה, זיהוי סוג כספת |
| `app/vaultmount/recovery.py` | מפתחות שחזור של 44 מילים תואמי Cryptomator |
| `app/vaultmount/paths.py`, `i18n.py`, `log.py`, `update.py`, `tray.py` | נתיבים והגדרות פורטבליות, תרגום, לוג, בדיקת עדכונים, אייקון |
| `tools/get-cli.ps1` | הורדה ואימות GPG של cryptomator-cli |
| `tests/` | בדיקות יחידה ומקצה לקצה |
| `installer/VaultMount.iss` | סקריפט Inno Setup (מתקין אופציונלי שיכול לצרף WinFsp) |
| `.github/workflows/build.yml` | CI: lint, בדיקות, בנייה, קובץ release |
| `docs/HANDOFF.md` | הערות עיצוב ולקחים למתחזקים (ולעוזרי AI) |

## רישוי

GPL-3.0, ראה [LICENSE](LICENSE). רכיבי צד שלישי והרישיונות שלהם ב-[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
Cryptomator הוא סימן מסחרי של Skymatic GmbH. VaultMount הוא פרויקט עצמאי ואינו קשור ל-Skymatic.
