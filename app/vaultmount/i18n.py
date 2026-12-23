"""Tiny i18n: English strings are the keys; Hebrew translations below. tr() returns the key unchanged
for any string that has no translation, so adding a language can never break the UI."""
_lang = "en"
LANGUAGES = {"en": "English", "he": "עברית"}


def set_language(code):
    global _lang
    _lang = code if code in LANGUAGES else "en"


def language():
    return _lang


def tr(s):
    if _lang == "en":
        return s
    return TRANSLATIONS.get(_lang, {}).get(s, s)


HE = {
    # tabs
    "Unlock": "פתיחה",
    "New vault": "כספת חדשה",
    "Tools": "כלים",
    "About": "אודות",
    # unlock tab
    "Vault folder": "תיקיית הכספת",
    "Browse…": "עיון…",
    "Drive letter": "אות כונן",
    "Password": "סיסמה",
    "Remember password (Windows Credential Manager)": "זכור סיסמה (Windows Credential Manager)",
    "Unlock automatically when the app starts": "פתח אוטומטית כשהאפליקציה עולה",
    "Open the drive in Explorer after unlocking": "פתח את הכונן בסייר אחרי הפתיחה",
    "Start with Windows": "הפעל עם ווינדוס",
    "Lock after": "נעל אחרי",
    "minutes without keyboard or mouse activity": "דקות ללא מקלדת או עכבר",
    "Lock when Windows is locked or goes to sleep": "נעל כשווינדוס ננעל או נכנס לשינה",
    "Locked": "נעול",
    "(WebDAV mode: install WinFsp for full speed)": "(מצב WebDAV: התקן WinFsp למהירות מלאה)",
    "Lock": "נעל",
    "Unlocking…": "פותח…",
    "Locking…": "נועל…",
    "Choose the Cryptomator vault folder": "בחר את תיקיית הכספת",
    "Please choose a vault folder.": "בחר תיקיית כספת.",
    "No free drive letter.": "אין אות כונן פנויה.",
    "cryptomator-cli.exe was not found next to the app.": "cryptomator-cli.exe לא נמצא ליד האפליקציה.",
    "cryptomator-cli.exe was not found.": "cryptomator-cli.exe לא נמצא.",
    "Put the cryptomator-cli folder next to the app.": "שים את התיקייה cryptomator-cli ליד האפליקציה.",
    "Could not store the password:": "לא ניתן לשמור את הסיסמה:",
    "Could not create the startup shortcut:": "לא ניתן ליצור קיצור דרך להפעלה אוטומטית:",
    "The vault was unmounted.": "הכספת נותקה.",
    "Vault locked:": "הכספת ננעלה:",
    "Windows locked": "ווינדוס ננעל",
    "computer going to sleep": "המחשב נכנס לשינה",
    "the vault's drive was disconnected": "הכונן של הכספת נותק",
    "no activity for": "אין פעילות במשך",
    "minutes": "דקות",
    "Update available:": "עדכון זמין:",
    # vault problems
    "This folder does not look like a Cryptomator vault\n(no vault.cryptomator / masterkey.cryptomator).":
        "התיקייה הזו לא נראית כמו כספת Cryptomator\n(אין vault.cryptomator / masterkey.cryptomator).",
    "This folder does not look like a Cryptomator vault.": "התיקייה הזו לא נראית כמו כספת Cryptomator.",
    "This vault belongs to a Cryptomator Hub. Hub vaults need the official Cryptomator app.":
        "הכספת הזו שייכת ל-Cryptomator Hub. כספות Hub דורשות את האפליקציה הרשמית של Cryptomator.",
    "This vault uses an older vault format": "הכספת הזו בפורמט ישן",
    "Open it once in the official Cryptomator app to upgrade it, then it will work here.":
        "פתח אותה פעם אחת באפליקציה הרשמית של Cryptomator כדי לשדרג אותה, ואז היא תעבוד כאן.",
    "This vault uses a newer vault format": "הכספת הזו בפורמט חדש יותר",
    "than the bundled cryptomator-cli supports. Please update VaultMount.": "ממה ש-cryptomator-cli המצורף תומך בו. עדכן את VaultMount.",
    "The key file is missing:": "קובץ המפתח חסר:",
    # cli messages
    "Wrong password.": "סיסמה שגויה.",
    "WinFsp does not seem to be installed.": "נראה ש-WinFsp לא מותקן.",
    "The cryptomator-cli process stopped.": "התהליך של cryptomator-cli נעצר.",
    "No details were reported by cryptomator-cli.": "cryptomator-cli לא דיווח פרטים.",
    "WinFsp is not installed on this computer, so the vault will be mounted through Windows' built-in WebDAV client.":
        "WinFsp לא מותקן במחשב הזה, ולכן הכספת תיפתח דרך לקוח ה-WebDAV המובנה של ווינדוס.",
    "This works without installing anything, but it is slower and on a stock Windows files larger "
    "than about 47 MB cannot be written. For full speed install WinFsp once (https://winfsp.dev).":
        "זה עובד בלי להתקין כלום, אבל איטי יותר, ובווינדוס רגיל אי אפשר לכתוב קבצים גדולים מכ-47MB. "
        "למהירות מלאה התקן WinFsp פעם אחת (https://winfsp.dev).",
    # new vault tab
    "Create in folder": "צור בתיקייה",
    "Vault name": "שם הכספת",
    "Confirm password": "אימות סיסמה",
    "Create vault": "צור כספת",
    "Creating…": "יוצר…",
    "Created": "נוצרה",
    "Creates an empty, standard Cryptomator vault (format 8) that the official apps can open too. "
    "The vault is a normal folder: put it on an external drive or in a cloud-synced folder.":
        "יוצר כספת Cryptomator סטנדרטית וריקה (פורמט 8) שגם האפליקציות הרשמיות פותחות. "
        "הכספת היא תיקייה רגילה: אפשר לשים אותה על כונן חיצוני או בתיקייה שמסונכרנת לענן.",
    "You will be shown a recovery key. It is the only way back in if you forget the password.":
        "יוצג לך מפתח שחזור. זו הדרך היחידה לחזור פנימה אם תשכח את הסיסמה.",
    "Where should the new vault folder be created?": "איפה ליצור את תיקיית הכספת החדשה?",
    "Please choose the folder in which to create the vault.": "בחר את התיקייה שבה תיווצר הכספת.",
    "Please enter a valid vault name (it becomes a folder name).": "הזן שם כספת תקין (הוא הופך לשם תיקייה).",
    "The password must be at least 8 characters long.": "הסיסמה חייבת להכיל לפחות 8 תווים.",
    "The two passwords do not match.": "שתי הסיסמאות אינן זהות.",
    "already exists and is not empty.": "כבר קיימת ואינה ריקה.",
    "Could not create the vault:": "לא ניתן ליצור את הכספת:",
    # recovery key dialog
    "Recovery key": "מפתח שחזור",
    "Recovery key for": "מפתח שחזור עבור",
    "These 44 words are the only way to regain access if you forget the password. "
    "Print them or save them somewhere safe, away from the vault. Anyone who has them can open the vault. "
    "The key also works in the official Cryptomator app.":
        "44 המילים האלה הן הדרך היחידה לקבל גישה מחדש אם תשכח את הסיסמה. "
        "הדפס אותן או שמור אותן במקום בטוח, הרחק מהכספת. כל מי שמחזיק בהן יכול לפתוח את הכספת. "
        "המפתח עובד גם באפליקציה הרשמית של Cryptomator.",
    "Copy": "העתק",
    "Cut": "גזור",
    "Paste": "הדבק",
    "Select all": "בחר הכל",
    "Save to file…": "שמור לקובץ…",
    "Save recovery key": "שמירת מפתח שחזור",
    "Close": "סגור",
    "Cancel": "ביטול",
    # tools tab
    "These tools work on the vault selected in the Unlock tab, while it is locked. "
    "The old key file is always kept as a .bkup copy next to the new one.":
        "הכלים האלה פועלים על הכספת שנבחרה בטאב פתיחה, כשהיא נעולה. "
        "קובץ המפתח הישן נשמר תמיד כעותק .bkup ליד החדש.",
    "Vault:": "כספת:",
    "(none selected)": "(לא נבחרה)",
    "Show recovery key…": "הצג מפתח שחזור…",
    "44 words that restore access if the password is lost (asks for the current password).":
        "44 מילים שמחזירות גישה אם הסיסמה אבדה (דורש את הסיסמה הנוכחית).",
    "Change password…": "שנה סיסמה…",
    "Re-encrypts the key file with a new password. The data itself is untouched.":
        "מצפין מחדש את קובץ המפתח בסיסמה חדשה. המידע עצמו לא משתנה.",
    "Reset password with recovery key…": "איפוס סיסמה עם מפתח שחזור…",
    "Lost the password? Enter the recovery key and choose a new password.": "שכחת את הסיסמה? הזן את מפתח השחזור ובחר סיסמה חדשה.",
    "Open log folder": "פתח את תיקיית הלוג",
    "The log never contains passwords. Attach it when reporting a problem.": "הלוג לעולם לא מכיל סיסמאות. צרף אותו כשאתה מדווח על בעיה.",
    "Please choose a vault folder in the Unlock tab first.": "בחר קודם תיקיית כספת בטאב פתיחה.",
    "Lock the vault first.": "נעל קודם את הכספת.",
    "Show recovery key": "הצגת מפתח שחזור",
    "Current password": "סיסמה נוכחית",
    "Show": "הצג",
    "Change password": "שינוי סיסמה",
    "New password": "סיסמה חדשה",
    "Confirm new password": "אימות סיסמה חדשה",
    "Change": "שנה",
    "The password was changed.": "הסיסמה שונתה.",
    "Reset password with recovery key": "איפוס סיסמה עם מפתח שחזור",
    "Recovery key (44 words)": "מפתח שחזור (44 מילים)",
    "Reset": "אפס",
    "The recovery key proves you own the vault; a new key file is written with the new password. "
    "The previous key file is kept as a .bkup copy.":
        "מפתח השחזור מוכיח שהכספת שלך; קובץ מפתח חדש נכתב עם הסיסמה החדשה. "
        "קובץ המפתח הקודם נשמר כעותק .bkup.",
    "The password was reset. You can unlock the vault with the new password now.": "הסיסמה אופסה. אפשר לפתוח את הכספת עם הסיסמה החדשה.",
    "This recovery key does not belong to this vault.": "מפתח השחזור הזה לא שייך לכספת הזו.",
    "A recovery key has an even number of words.": "למפתח שחזור יש מספר זוגי של מילים.",
    "The recovery key has a typo (checksum mismatch).": "יש שגיאת הקלדה במפתח השחזור (סכום הביקורת לא תואם).",
    # about tab
    "Open a Cryptomator vault as a regular drive letter. One window, a password, a drive.":
        "פתיחת כספת Cryptomator כאות כונן רגילה. חלון אחד, סיסמה, כונן.",
    "Developed by": "פותח על ידי",
    "software developer.": "מפתח תוכנה.",
    "I wanted a vault that opens with just a password and behaves like any other drive, "
    "on my own computers and from a portable drive, without a complicated interface. "
    "So I built this front-end on top of the official, open-source Cryptomator engine: "
    "the encryption and the drive mounting are done by cryptomator-cli, unchanged. "
    "This app only provides the simple window, the tray icon, auto-locking and vault creation.":
        "רציתי כספת שנפתחת רק עם סיסמה ומתנהגת כמו כל כונן אחר, במחשבים שלי ומכונן נייד, בלי ממשק מסובך. "
        "אז בניתי את המעטפת הזו מעל המנוע הרשמי והפתוח של Cryptomator: ההצפנה והעלאת הכונן נעשות על ידי "
        "cryptomator-cli ללא שינוי. האפליקציה הזו מספקת רק את החלון הפשוט, אייקון המגש, הנעילה האוטומטית ויצירת הכספות.",
    "Language": "שפה",
    "The language changes the next time the app starts.": "השפה תשתנה בהפעלה הבאה של האפליקציה.",
    "Check for updates when the app starts (one request to GitHub, no personal data)":
        "בדוק עדכונים בהפעלה (בקשה אחת ל-GitHub, בלי מידע אישי)",
    "Check now": "בדוק עכשיו",
    "Checking…": "בודק…",
    "Update checks are not configured in this build.": "בדיקת עדכונים לא מוגדרת בגרסה הזו.",
    "Could not reach GitHub.": "אין גישה ל-GitHub.",
    "You have the latest version.": "יש לך את הגרסה העדכנית.",
    "Version": "גרסה",
    "is available. Click to open the download page.": "זמינה. לחץ לפתיחת דף ההורדה.",
    "Built on: cryptomator-cli 0.7.1 and cryptofs/cryptolib by Skymatic (Cryptomator), WinFsp by Bill Zissimopoulos.":
        "מבוסס על: cryptomator-cli 0.7.1 ו-cryptofs/cryptolib של Skymatic (Cryptomator), WinFsp של Bill Zissimopoulos.",
    "License: GPL-3.0. Cryptomator components are GPLv3/AGPLv3. Cryptomator is a trademark of Skymatic GmbH; this is an independent project.":
        "רישיון: GPL-3.0. רכיבי Cryptomator הם GPLv3/AGPLv3. Cryptomator הוא סימן מסחרי של Skymatic GmbH; זהו פרויקט עצמאי.",
    # tray
    "Open": "פתח",
    "Open drive in Explorer": "פתח את הכונן בסייר",
    "Exit": "יציאה",
    "locked": "נעול",
    "unlocked": "פתוח",
}

TRANSLATIONS = {"he": HE}
