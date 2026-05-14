# NP/ECI Project Schedule Visualization

## Run on company LAN

```powershell
pip install -r requirements.txt
py init_db.py
py app.py
```

Default bind:

```text
0.0.0.0:5555
```

Open on this machine:

```text
http://127.0.0.1:5555
```

Open from other computers in the company LAN:

```text
http://192.168.1.102:5555
```

If Windows Firewall blocks access, allow inbound TCP port `5555`.

Optional override:

```powershell
$env:APP_HOST="0.0.0.0"
$env:APP_PORT="5555"
$env:APP_DEBUG="0"
py app.py
```
