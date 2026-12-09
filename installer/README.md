# Windows installer

`build-installer.ps1` makes `dist\Manicule-Setup.exe`, a normal setup wizard:

- installs for the current user only (no administrator prompt) into `%LOCALAPPDATA%\Programs\Manicule`
- carries its own Python, Node.js and libraries, so the person installing needs nothing else except Chrome or Edge
- adds a Start menu entry, an optional desktop shortcut and an entry in Settings, Apps (with an uninstaller)
- opens `.manicule` files (and older `.eb` files) with Manicule
- keeps documents in `Documents\Manicule` and settings in `%LOCALAPPDATA%\Manicule`; uninstalling never touches documents
- upgrades an installed Essay Builder in place: same AppId and folder, the old shortcuts are replaced, and the app moves its old folders to the new names on first start

## Build it

You need Windows, Python 3.10+, Node.js 18+ and an internet connection.

```
powershell -ExecutionPolicy Bypass -File installer\build-installer.ps1
```

The script installs [Inno Setup](https://jrsoftware.org/isinfo.php) with winget if it is missing. The result is `installer\dist\Manicule-Setup.exe`.

To publish it, attach the file to a GitHub release.
