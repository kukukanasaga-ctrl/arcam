$root = 'C:\Users\USER\Desktop\recruit-bot'
$env:PYTHONPATH = "$root\.venv\Lib\site-packages"
Start-Process -FilePath 'C:\Python315\python.exe' -ArgumentList 'bot.py' -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput "$root\bot.log" -RedirectStandardError "$root\bot.err.log"
Start-Process -FilePath 'C:\Python315\python.exe' -ArgumentList 'admin_server.py' -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput "$root\admin.log" -RedirectStandardError "$root\admin.err.log"
