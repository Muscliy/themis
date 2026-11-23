import fs from 'node:fs'
import path from 'node:path'

import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

/**
 * 与后端共用 config/themis.config.json：
 * 前端只关心端口和 API 代理目标，不直连数据库。
 * 找不到配置时回落到原来的默认值，保证单独拷贝 frontend 目录也能跑。
 */
interface SharedConfig {
  frontend?: {
    port?: number
    api_proxy_target?: string
  }
}

function findConfigFile(): string | null {
  if (process.env.THEMIS_CONFIG) return process.env.THEMIS_CONFIG
  let dir = process.cwd()
  for (let depth = 0; depth < 6; depth += 1) {
    const candidate = path.join(dir, 'config', 'themis.config.json')
    if (fs.existsSync(candidate)) return candidate
    const parent = path.dirname(dir)
    if (parent === dir) break
    dir = parent
  }
  return null
}

function loadSharedConfig(): SharedConfig {
  const file = findConfigFile()
  if (!file) {
    console.warn('[vite] 未找到 config/themis.config.json，使用默认端口与代理')
    return {}
  }
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8')) as SharedConfig
  } catch (err) {
    console.warn(`[vite] 统一配置解析失败（${file}）：${String(err)}，使用默认值`)
    return {}
  }
}

const shared = loadSharedConfig()
const port = shared.frontend?.port ?? 5173
const apiTarget = shared.frontend?.api_proxy_target ?? 'http://localhost:8000'

const proxy = {
  '/api': {
    target: apiTarget,
    changeOrigin: true,
  },
}

export default defineConfig({
  plugins: [react()],
  server: {
    port,
    proxy,
  },
  preview: {
    port,
    proxy,
  },
})
