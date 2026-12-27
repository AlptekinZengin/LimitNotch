' LimitNotch launcher: starts the app without a console window.
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
klasor = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = klasor
sh.Run "pyw -3 """ & klasor & "\limitnotch.pyw""", 1, False
