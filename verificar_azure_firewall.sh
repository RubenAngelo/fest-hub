#!/bin/bash

# Script para verificar e documentar configuração do firewall do Azure

echo "🔍 VERIFICAÇÃO DO FIREWALL DO AZURE"
echo "==================================="
echo ""
echo "⚠️ IMPORTANTE: Este script apenas verifica a configuração local."
echo "   Para configurar o NSG (Network Security Group) do Azure, você precisa:"
echo ""
echo "   1. Acessar o Portal do Azure (portal.azure.com)"
echo "   2. Ir em: Virtual Machines > sua VM > Networking"
echo "   3. Verificar se há regras de entrada (Inbound) permitindo:"
echo "      - Porta 80 (HTTP)"
echo "      - Porta 443 (HTTPS)"
echo "      - Porta 22 (SSH)"
echo ""
echo "📋 Verificando configuração local..."
echo ""

# 1. Verificar firewall local (UFW)
echo "1️⃣ Firewall local (UFW):"
if command -v ufw &> /dev/null; then
    sudo ufw status verbose
else
    echo "ℹ️ UFW não está instalado"
fi
echo ""

# 2. Verificar se as portas estão abertas localmente
echo "2️⃣ Portas abertas localmente:"
echo "   Porta 80 (HTTP):"
sudo ss -tlnp | grep ":80 " && echo "   ✅ Porta 80 está aberta" || echo "   ❌ Porta 80 não está aberta"
echo ""
echo "   Porta 443 (HTTPS):"
sudo ss -tlnp | grep ":443 " && echo "   ✅ Porta 443 está aberta" || echo "   ⚠️ Porta 443 não está aberta (normal se não tiver SSL)"
echo ""
echo "   Porta 5000 (Gunicorn):"
sudo ss -tlnp | grep ":5000 " && echo "   ✅ Porta 5000 está aberta (apenas local)" || echo "   ❌ Porta 5000 não está aberta"
echo ""

# 3. Verificar IP público
echo "3️⃣ IP Público da VM:"
PUBLIC_IP=$(curl -s ifconfig.me 2>/dev/null || curl -s ipinfo.io/ip 2>/dev/null || echo "Não detectado")
echo "   IP Público: $PUBLIC_IP"
echo "   IP Esperado: 40.67.137.36"
if [ "$PUBLIC_IP" = "40.67.137.36" ]; then
    echo "   ✅ IP corresponde!"
else
    echo "   ⚠️ IP não corresponde ao esperado"
fi
echo ""

# 4. Testar conectividade externa
echo "4️⃣ Testando conectividade externa..."
echo "   Testando se a porta 80 responde externamente:"
if timeout 5 bash -c "echo > /dev/tcp/$PUBLIC_IP/80" 2>/dev/null; then
    echo "   ✅ Porta 80 responde externamente"
else
    echo "   ❌ Porta 80 NÃO responde externamente (pode ser bloqueada pelo NSG)"
fi
echo ""

echo "✅ Verificação concluída!"
echo ""
echo "📝 PRÓXIMOS PASSOS:"
echo ""
echo "Se a porta 80 não responder externamente, configure o NSG do Azure:"
echo ""
echo "1. Acesse: https://portal.azure.com"
echo "2. Vá em: Virtual Machines > sua VM > Networking"
echo "3. Clique em 'Add inbound port rule'"
echo "4. Adicione regras:"
echo "   - Name: Allow-HTTP"
echo "   - Priority: 1000"
echo "   - Port: 80"
echo "   - Protocol: TCP"
echo "   - Action: Allow"
echo "   - Source: Any"
echo ""
echo "   - Name: Allow-HTTPS"
echo "   - Priority: 1001"
echo "   - Port: 443"
echo "   - Protocol: TCP"
echo "   - Action: Allow"
echo "   - Source: Any"
echo ""
echo "5. Salve as regras"
echo ""
echo "Ou via Azure CLI (se tiver instalado):"
echo "   az network nsg rule create \\"
echo "     --resource-group <seu-resource-group> \\"
echo "     --nsg-name <nome-do-nsg> \\"
echo "     --name Allow-HTTP \\"
echo "     --priority 1000 \\"
echo "     --protocol Tcp \\"
echo "     --destination-port-ranges 80 \\"
echo "     --access Allow"



