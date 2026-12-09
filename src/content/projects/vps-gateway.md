---
title: '轻量 VPS 安全底座与网关'
subtitle: '2.4 GiB 轻量主机的源站隐身、最小权限与 Caddy Unix Socket 模块化网关'
foldedTitle: '安全底座'
summary: '为 2 vCPU、2.4 GiB 内存的轻量云主机构建最小攻击面底座：关闭明文入站、仅对 Cloudflare 边缘网段开放 HTTPS、并收口 Caddy 管理面至 Unix Socket。'
year: '2026'
role: '架构 · 运维'
stack: 'Ubuntu · UFW · Caddy · Cloudflare Origin CA'
status: '稳定运行'
---

## 一、最小权限与网络边界收敛

公网轻量主机上线后的几分钟内便会面对高频自动化扫描。与其事后排查日志，不如在投入使用前把系统边界一次性收敛到位：

- **非标准端口与公钥独占**：SSH 迁离默认端口，彻底禁用密码登录与 root 密码交互，仅保留 Ed25519 公钥认证。
- **默认掩码与拥塞控制**：全局收紧 `umask 027` 防止新建文件意外暴露全局可读权限，并开启 `BBR + fq` 队列管理，改善小带宽实例在跨洋链路上的吞吐稳定性。

```bash
# 内核网络拥塞控制与队列调优
cat <<'EOF' | sudo tee /etc/sysctl.d/99-bbr.conf
net.core.default_qdisc = fq
net.ipv4.tcp_congestion_control = bbr
EOF
sudo sysctl --system
```

## 二、源站隐身（Origin Cloaking）

传统建站把 `80` 和 `443` 端口直接暴露给全网，源站 IP 一旦被探测便会绕过 CDN 承受直连扫描与恶意探测。这套底座采用严格的源站隐身策略：

1. **彻底关闭 80 端口**：主机不接受任何明文 HTTP 入站请求，重定向统一交给边缘层完成。
2. **443 端口白名单化**：防火墙仅放行 Cloudflare 官方公布的边缘回源 IPv4 / IPv6 网段，其余任何来源对 443 端口的直连包一律丢弃。
3. **Origin CA 端到端严加密**：边缘节点到源站 Caddy 之间使用 Cloudflare 签发的长期通配符证书，并锁定 `Full (strict)` SSL 校验模式。

```bash
# 仅允许 Cloudflare 回源网段访问 443 端口（示例片段）
sudo ufw default deny incoming
sudo ufw default allow outgoing
for cidr in 173.245.48.0/20 103.21.244.0/22 103.22.200.0/22; do
  sudo ufw allow proto tcp from "$cidr" to any port 443 comment 'cloudflare-edge'
done
sudo ufw enable
```

## 三、Caddy Unix Socket 模块化网关

Web 网关选用轻巧可靠的 Caddy，并刻意将默认监听本地 TCP 的管理接口改写为受文件权限保护的 Unix Socket，避免本机非授权进程越权探测或修改路由状态。

所有服务站点按子域名拆分为独立配置模块，互不干扰。每当有新的独立小工具上线，只需在站点配置目录新增一份声明片段并重载服务即可，既不牵动宿主机底座，也让这台 2.4 GiB 内存的小机器长期保持极低的内存常驻与可预期的运行状态。
