<div align="center" dir="rtl">

<img src="app/vaultmount.ico" width="72" alt="VaultMount">

# VaultMount

**פתיחת כספת Cryptomator כאות כונן רגילה בווינדוס.<br>חלון אחד, סיסמה, כונן.**

[![Latest release](https://img.shields.io/github/v/release/amir684/VaultMount?label=download&color=2ea44f)](https://github.com/amir684/VaultMount/releases/latest)
[![Build](https://github.com/amir684/VaultMount/actions/workflows/build.yml/badge.svg)](https://github.com/amir684/VaultMount/actions/workflows/build.yml)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)
![Windows 10/11](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6)

[**הורדה**](https://github.com/amir684/VaultMount/releases/latest) · [English](README.md) · [אבטחה](SECURITY.md) · [שינויים](CHANGELOG.md)

<img src="docs/screenshots/unlock-he.png" width="540" alt="החלון הראשי של VaultMount בעברית">

</div>

VaultMount היא מעטפת קטנה וניידת מעל המנוע הרשמי והפתוח של [Cryptomator](https://cryptomator.org).
היא לא מממשת הצפנה משלה: `cryptomator-cli` הרשמי (מצורף, מאומת בחתימת GPG) מפענח את הכספת ומעלה אותה
ככונן דרך WinFsp. VaultMount מוסיפה את החלק שאנשים באמת נוגעים בו:

- **חלון אחד**: תיקיית כספת, אות כונן, סיסמה, **פתיחה**. הכספת מופיעה ככונן רגיל (`V:`) והאפליקציה יושבת במגש המערכת.
- **ננעלת לבד**: אחרי N דקות ללא פעילות, ב-Win+L, בכניסה לשינה, וכשהכונן של הכספת נשלף.
- **נוחות כשרוצים**: זכירת סיסמה ב-Windows Credential Manager, פתיחה אוטומטית, הפעלה עם ווינדוס.
- **פורטבלית באמת**: ההגדרות נוסעות ב-`config.json` ליד ה-exe, נתיבי כספת יחסיים, זיהוי כספת שיושבת ליד האפליקציה,
  ומצב WebDAV כגיבוי כשאין WinFsp במחשב.
- **כלים לכספת**: יצירת כספות חדשות (פורמט 8, אותו פורמט של האפליקציות הרשמיות), מפתחות שחזור של 44 מילים בפורמט של Cryptomator,
  שינוי סיסמה ואיפוס סיסמה עם מפתח השחזור.
- **ממשק בעברית ובאנגלית.**
- **בלי טלמטריה.** הבקשה היחידה לרשת היא בדיקת עדכונים אופציונלית מול GitHub Releases, שאפשר לכבות.

<table>
<tr>
<td><img src="docs/screenshots/new-vault-he.png" alt="יצירת כספת"></td>
<td><img src="docs/screenshots/tools-he.png" alt="כלים: מפתח שחזור, שינוי ואיפוס סיסמה"></td>
</tr>
</table>

## התקנה ושימוש

1. [הורד](https://github.com/amir684/VaultMount/releases/latest) את `VaultMount-portable-win-x64.zip` וחלץ לכל מקום (גם כונן חיצוני).
2. התקן [WinFsp](https://winfsp.dev) פעם אחת (2MB, דורש מנהל). בלעדיו VaultMount עובדת במצב WebDAV,
   שאיטי יותר ומוגבל לקבצים של כ-47MB בווינדוס שלא נגעו בו.
3. הרץ `VaultMount.exe`, בחר את תיקיית הכספת (או צור אחת בטאב *כספת חדשה*), הקלד סיסמה, **פתיחה**.

> **Windows SmartScreen** עשוי להציג "Windows protected your PC" בהפעלה הראשונה, כי ה-exe עוד לא חתום.
> לחץ *More info* ואז *Run anyway*. כל גרסה נבנית מהריפו הזה ב-[GitHub Actions](https://github.com/amir684/VaultMount/actions),
> כך שאפשר לבדוק בדיוק מה נכנס אליה.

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
| `app/vaultmount/recovery.py` | מפתחות שחזור של 44 מילים בפורמט של Cryptomator |
| `app/vaultmount/paths.py`, `i18n.py`, `log.py`, `update.py`, `tray.py` | נתיבים והגדרות פורטבליות, תרגום, לוג, בדיקת עדכונים, אייקון |
| `tools/get-cli.ps1` | הורדה ואימות GPG של cryptomator-cli |
| `tests/` | בדיקות יחידה ומקצה לקצה |
| `installer/VaultMount.iss` | סקריפט Inno Setup (מתקין אופציונלי שיכול לצרף WinFsp) |
| `.github/workflows/build.yml` | CI: lint, בדיקות, בנייה, release על כל תג |
| `docs/HANDOFF.md` | הערות עיצוב ולקחים למתחזקים (ולעוזרי AI) |

## רישוי

GPL-3.0, ראה [LICENSE](LICENSE). רכיבי צד שלישי והרישיונות שלהם ב-[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
Cryptomator הוא סימן מסחרי של Skymatic GmbH. VaultMount הוא פרויקט עצמאי ואינו קשור ל-Skymatic.

פותח על ידי אמיר יהוד (Amir Yahud). אם VaultMount שימושית לך, ⭐ בגיטהב עוזר לאחרים למצוא אותה.
