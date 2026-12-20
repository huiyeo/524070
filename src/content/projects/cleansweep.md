---
title: 'CleanSweep'
foldedTitle: '应用卸载'
summary: '基于 Rust、Tauri v2 与 React 打造的开源 Windows 应用卸载与系统清理工具，整合进程树卸载检测、风险分级残留扫描、无损启动项管理与快照式安装追踪。'
githubRepo: 'huiyeo/cleansweep'
pros:
  - '基于 Windows Job Object 与完成门禁追踪完整卸载进程树，避免向导未结束就误扫残留'
  - '残留扫描内置风险分级与系统安全护栏，严格拦截关键系统目录与核心注册表误删'
  - '支持桌面程序与 Microsoft Store 应用卸载、Explorer 原生无损启动项开关及安装前后快照回滚'
  - 'Rust 核心搭配 Tauri v2 桌面外壳与本地字体栈，安装包约 2–3 MB，MIT 协议开源'
cons:
  - '仅面向 Windows 桌面环境，且依赖系统 WebView2 运行时'
  - '启发式残留扫描与强制移除存在误判边界，高风险项仍需人工复核确认'
  - '仍处于早期迭代阶段，部分冷门安装器与边缘卸载场景仍在持续补齐'
  - '快照式安装追踪需在安装前手动开启基线扫描，无法回溯此前已安装软件的完整变更'
---
