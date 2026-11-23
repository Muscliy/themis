-- Themis 数据库初始化（仅在数据目录为空、首次启动时执行一次）
--
-- 注意：库名 / 用户由 compose 的 POSTGRES_DB / POSTGRES_USER 创建，
-- 这里只做与业务无关的通用设置，避免把账号密码写进 SQL。

-- 中文模糊检索（后续「数据管理」按位号 / 料号搜索可用）
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 时间统一按东八区显示（服务端存储仍是 timestamptz 语义）
ALTER DATABASE themis SET timezone TO 'Asia/Shanghai';

-- 业务表由后端启动时 create_all 创建，这里不建表，
-- 避免与 ORM 定义不一致（表结构以 app/models 为唯一来源）。
