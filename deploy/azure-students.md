# Azure for Students (no credit card)

**What you get:** student credit (about US$100 for 12 months) plus a small free VM size (B1s). No card: you prove
you are a student with your college email. Offers can change: check https://azure.microsoft.com/free/students.

## A. Make the account (10 minutes)
1. Go to https://azure.microsoft.com/free/students and click **Start free**.
2. Sign in with a Microsoft account (or create one), then verify with your **college email** (a code is sent there).
   Fill in your name and phone. No card is asked.
3. You land in the **Azure portal** (https://portal.azure.com).

## B. Create the server (5 minutes)
1. In the portal search bar type **Virtual machines** → **Create** → **Azure virtual machine**.
2. **Basics** tab:
   - Subscription: *Azure for Students*. Resource group: **Create new** → `tg-agent`.
   - Virtual machine name: `tg-agent`. Region: **(Asia Pacific) Central India** (any region that offers B1s is fine).
   - Image: **Ubuntu Server 24.04 LTS - x64 Gen2** (22.04 also fine).
   - Size: **Standard_B1s** (click *See all sizes* and search `B1s` if it isn't shown).
   - Authentication type: **SSH public key**. Username: `azureuser`.
   - SSH public key source: **Use existing public key** → paste the output of `cat ~/.ssh/tg-agent.pub`
     (from step 1 of [README.md](README.md)).
   - Public inbound ports: **Allow selected ports** → **SSH (22)**.
3. **Disks** tab: OS disk type **Standard SSD** is fine.
4. **Review + create** → **Create**. Wait until it says *Your deployment is complete* → **Go to resource**.
5. Copy the **Public IP address** from the VM page.

## C. Deploy
```bash
bash scripts/deploy.sh azureuser@<PUBLIC-IP> ~/.ssh/tg-agent
```
Tell the AI (if an AI is deploying): *platform Azure, user `azureuser`, IP `<PUBLIC-IP>`, key `~/.ssh/tg-agent`.*

### Optional: let the AI create the VM with the Azure CLI
Install the CLI (https://learn.microsoft.com/cli/azure/install-azure-cli), then **you** run `az login` (a browser opens;
you sign in there; nothing secret is typed in the chat). The AI can then run:
```bash
az group create -n tg-agent -l centralindia
az vm create -g tg-agent -n tg-agent --image Ubuntu2404 --size Standard_B1s --admin-username azureuser \
  --ssh-key-values ~/.ssh/tg-agent.pub --public-ip-sku Standard --query publicIpAddress -o tsv
```

## D. Keep an eye on it / clean up
- Credit left: portal → **Education** (or *Subscriptions* → *Azure for Students*).
- When P2 is over: portal → **Resource groups** → `tg-agent` → **Delete resource group** (removes the VM, disk and IP together).
