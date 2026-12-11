# CollabIQ ko 24 ghante online chalana (Azure for Students)

Is ke baad CollabIQ ek online server par chalegi:
- link hamesha ek hi rahega, jaise `https://collabiq-tayyaba.centralindia.cloudapp.azure.com`
- aap ka laptop band ho tab bhi team aur teacher kisi bhi waqt kaam kar sakenge (laptop aur mobile dono par)
- har raat database ka backup khud ban jayega (pichle 14 din ke backups rakhe jate hain)

Kharcha: **Azure for Students** university email se milta hai, is mein credit card nahi lagta aur 12 mahine ke liye $100 credit milta hai.
Chhota server (B1s) students ki free services mein shamil hai. Credit khatam ho jaye to subscription band ho jati hai, card se paise nahi katte.

---

## Step 1: Azure for Students account
1. Browser mein kholein: **azure.microsoft.com/free/students**, phir **Start free** par click karein.
2. Apni **university email** (`@itu.edu.pk`) se sign up karein aur email verify karein.
3. Jab "Azure for Students" subscription ban jaye, **portal.azure.com** khol lein.

## Step 2: Server (Virtual Machine) banayein
Portal mein upar search karein: **Virtual machines**, phir **Create → Azure virtual machine**.

| Field | Kya chunna hai |
|---|---|
| Subscription | Azure for Students |
| Resource group | Create new → `collabiq` |
| Virtual machine name | `collabiq` |
| Region | Jo qareeb ho aur allowed ho (masalan *Central India* ya *UAE North*). Agar error aaye to koi aur region chunein |
| Image | **Ubuntu Server 24.04 LTS** |
| Size | **B1s** (jis par "free services eligible" likha ho). Agar na mile to B2ats v2 |
| Authentication type | **Password** |
| Username | `azureuser` |
| Password | Ek mazboot password (yaad rakhein) |
| Public inbound ports | Allow selected ports: **SSH (22), HTTP (80), HTTPS (443)** |

Phir **Review + create**, aur us ke baad **Create** dabayein. 2–3 minute mein server ban jayega.

## Step 3: Server ko ek naam (link) dein
1. Server khol kar **Overview** par jayein.
2. **DNS name** ke saamne "Not configured" likha hoga. Us par click karein.
3. **DNS name label** mein likhein, masalan `collabiq-tayyaba`, phir **Save** karein.
4. Ab aap ka link yeh hoga: `collabiq-tayyaba.<region>.cloudapp.azure.com`. Yeh poora naam copy kar lein, neeche **DOMAIN** ki jagah yahi likhna hai.

## Step 4: App server par daalein (Windows PowerShell)
Start menu se **PowerShell** kholein. Jahan `collabiq.zip` rakhi hai, us folder mein jayein (masalan Downloads):

```powershell
cd $HOME\Downloads
scp .\collabiq.zip azureuser@DOMAIN:~
ssh azureuser@DOMAIN
```
Pehli dafa "Are you sure…?" poochega, `yes` likh kar Enter dabayein. Phir server ka password daalein (likhte waqt password nazar nahi aata, yeh normal hai).

Ab aap server ke andar hain. Yeh do commands chalayein, **DOMAIN** aur **APNI-EMAIL** ki jagah apni cheezein likhein:

```bash
sudo apt-get install -y unzip && unzip -o collabiq.zip
sudo bash collabiq/server/setup-server.sh DOMAIN APNI-EMAIL
```
- **APNI-EMAIL** woh email hai jis se aap CollabIQ mein apna account banayengi. Sirf yeh account web se Gemini key badal sakega.
- Script Gemini key poochegi. Paste kar ke Enter dabayein (key nazar nahi aayegi), ya sirf Enter daba kar baad mein app ke *AI settings* se daal dein.
- 5–10 minute lagenge. Aakhir mein hara likha aayega: **CollabIQ is running: https://DOMAIN**

## Step 5: Istemal shuru karein
1. Link kholein, **Register** par jayein aur apna account **wohi email** daal kar banayein.
2. **New project** banayein, phir **Team → Invite by link** se students aur teacher ko link bhejein (Copy ya WhatsApp).
3. Demo accounts server par band hain, kyunke un ka password sab ko maloom hai.

---

## App update karna (jab main naya collabiq.zip doon)
Data mehfooz rehta hai, sirf app badalti hai:
```powershell
scp .\collabiq.zip azureuser@DOMAIN:~
ssh azureuser@DOMAIN
```
```bash
unzip -o collabiq.zip && sudo bash collabiq/server/setup-server.sh DOMAIN APNI-EMAIL
```

## Backup apne laptop par lena
```powershell
scp azureuser@DOMAIN:/var/lib/collabiq/backups/* .\collabiq-backups\
```
(Pehle `mkdir collabiq-backups` kar lein. Agar permission ka error aaye to server par yeh chalayein: `sudo chmod -R a+r /var/lib/collabiq/backups`.)

## Masla ho to
| Masla | Hal |
|---|---|
| Link nahi khulta | Azure mein VM → **Networking** mein check karein ke ports **80 aur 443** allowed hain. DNS name sahi likha hai? |
| "CollabIQ did not start" | Server par chalayein: `sudo journalctl -u collabiq -n 60 --no-pager` aur us ka screenshot bhej dein |
| App dobara start karni ho | `sudo systemctl restart collabiq` |
| Server band karna (credit bachane ke liye) | Portal → VM → **Stop**. Dobara **Start** karne par link wohi rahega |

**Laptop wala data server par le jana (zaroori nahi):** agar aap ne laptop par apne asli account se kaam kiya hai to
`scp "$env:APPDATA\CollabIQ\collabiq.db" azureuser@DOMAIN:~` karein, phir setup ke aakhir mein `--import /home/azureuser/collabiq.db` laga dein.
Yeh sirf **pehli dafa** hota hai. Import ke waqt demo projects hata diye jate hain aur demo accounts band ho jate hain.
Agar aap ka project demo account (`tayyaba@demo…`) se bana tha to import mat karein, server par naya account bana kar naya project banayein.
