-- =============================================================
-- ChatBI 数据查询助手 · 建表脚本
-- 业务域：母婴家政服务（月嫂 / 育儿嫂 / 保洁）
--
-- 约定：
--   1. 所有金额字段单位为「分」，展示时除以 100
--   2. 每张表、每个字段都必须有 COMMENT —— 表召回靠的就是这些业务说明
--   3. 业务口径写进表注释，会随召回进入 prompt
-- =============================================================

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- -------------------------------------------------------------
-- 1. 城市
-- -------------------------------------------------------------
DROP TABLE IF EXISTS city;
CREATE TABLE city (
  id          INT          NOT NULL AUTO_INCREMENT COMMENT '城市ID，主键',
  name        VARCHAR(32)  NOT NULL COMMENT '城市名称，如上海、南京',
  province    VARCHAR(32)  NOT NULL COMMENT '所属省份',
  city_level  TINYINT      NOT NULL DEFAULT 3 COMMENT '城市等级：1一线 2新一线 3二线 4三线及以下',
  opened_at   DATE         NOT NULL COMMENT '业务开城日期',
  PRIMARY KEY (id),
  UNIQUE KEY uk_name (name),
  KEY idx_province (province)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='城市维度表：业务已开通的城市；订单、客户、阿姨均通过 city_id 关联；做「各城市」分组统计时的维度来源';

-- -------------------------------------------------------------
-- 2. 客户
-- -------------------------------------------------------------
DROP TABLE IF EXISTS customer;
CREATE TABLE customer (
  id           BIGINT       NOT NULL AUTO_INCREMENT COMMENT '客户ID，主键',
  name         VARCHAR(64)  NOT NULL COMMENT '客户姓名',
  phone        VARCHAR(20)  NOT NULL COMMENT '手机号',
  city_id      INT          NOT NULL COMMENT '所在城市ID，关联 city.id',
  gender       TINYINT      NOT NULL DEFAULT 0 COMMENT '性别：0未知 1男 2女',
  is_vip       TINYINT      NOT NULL DEFAULT 0 COMMENT '是否会员：0否 1是',
  source       VARCHAR(20)  NOT NULL COMMENT '获客渠道：微信/抖音/小红书/朋友介绍/门店/电话',
  register_at  DATETIME     NOT NULL COMMENT '注册时间',
  PRIMARY KEY (id),
  KEY idx_city (city_id),
  KEY idx_register (register_at),
  KEY idx_source (source)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='客户表：下单的雇主；用于客单价、复购率、渠道转化分析；复购定义为客户在 orders 中有效订单数大于1';

-- -------------------------------------------------------------
-- 3. 阿姨（服务提供者）
-- -------------------------------------------------------------
DROP TABLE IF EXISTS nanny;
CREATE TABLE nanny (
  id           BIGINT       NOT NULL AUTO_INCREMENT COMMENT '阿姨ID，主键',
  name         VARCHAR(64)  NOT NULL COMMENT '阿姨姓名',
  phone        VARCHAR(20)  NOT NULL COMMENT '手机号',
  city_id      INT          NOT NULL COMMENT '常驻城市ID，关联 city.id',
  skill        VARCHAR(20)  NOT NULL COMMENT '技能类别：月嫂/育儿嫂/保洁/养老护理',
  level        TINYINT      NOT NULL DEFAULT 1 COMMENT '星级：1初级 2中级 3高级 4金牌',
  work_years   INT          NOT NULL DEFAULT 0 COMMENT '从业年限，单位：年',
  status       TINYINT      NOT NULL DEFAULT 1 COMMENT '在职状态：0离职 1在职 2休假',
  rating       DECIMAL(3,2) NOT NULL DEFAULT 5.00 COMMENT '综合评分，0.00-5.00',
  join_at      DATE         NOT NULL COMMENT '入职日期',
  PRIMARY KEY (id),
  KEY idx_city_skill (city_id, skill),
  KEY idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='阿姨表：提供家政服务的服务者；用于阿姨接单量排行、评分分布、人效分析；接单量统计需关联 orders 且排除 status=9';

-- -------------------------------------------------------------
-- 4. 服务套餐
-- -------------------------------------------------------------
DROP TABLE IF EXISTS service_package;
CREATE TABLE service_package (
  id              INT          NOT NULL AUTO_INCREMENT COMMENT '套餐ID，主键',
  name            VARCHAR(64)  NOT NULL COMMENT '套餐名称，如「金牌月嫂26天」',
  category        VARCHAR(20)  NOT NULL COMMENT '服务类别：月嫂/育儿嫂/保洁/养老护理',
  duration_days   INT          NOT NULL COMMENT '服务天数，单位：天；保洁类为0表示按次',
  price           INT          NOT NULL COMMENT '套餐标准价，单位：分',
  commission_rate DECIMAL(5,4) NOT NULL DEFAULT 0.1500 COMMENT '平台佣金比例，0.1500表示15%',
  is_active       TINYINT      NOT NULL DEFAULT 1 COMMENT '是否在售：0下架 1在售',
  PRIMARY KEY (id),
  KEY idx_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='服务套餐表：月嫂26天/42天、育儿嫂长单等标准产品；price 单位为分；平台收入=sum(订单金额*commission_rate)';

-- -------------------------------------------------------------
-- 5. 预约单（下单前的意向单，注意：不是订单）
-- -------------------------------------------------------------
DROP TABLE IF EXISTS booking;
CREATE TABLE booking (
  id           BIGINT      NOT NULL AUTO_INCREMENT COMMENT '预约单ID，主键',
  customer_id  BIGINT      NOT NULL COMMENT '客户ID，关联 customer.id',
  city_id      INT         NOT NULL COMMENT '意向城市ID，关联 city.id',
  package_id   INT         NOT NULL COMMENT '意向套餐ID，关联 service_package.id',
  channel      VARCHAR(20) NOT NULL COMMENT '预约渠道：微信/抖音/小红书/电话/门店',
  expect_date  DATE        NOT NULL COMMENT '期望服务开始日期',
  status       TINYINT     NOT NULL DEFAULT 0 COMMENT '预约状态：0待跟进 1已跟进 2已转订单 3已流失',
  created_at   DATETIME    NOT NULL COMMENT '预约创建时间',
  PRIMARY KEY (id),
  KEY idx_customer (customer_id),
  KEY idx_status_created (status, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='预约意向单表：客户下单前的咨询意向，尚未成交；【重要】本表不是订单，统计订单量/成交额必须用 orders 表，不要用本表；预约转化率=status为2的数量/总预约数';

-- -------------------------------------------------------------
-- 6. 订单主表（核心事实表）
-- -------------------------------------------------------------
DROP TABLE IF EXISTS orders;
CREATE TABLE orders (
  id           BIGINT   NOT NULL AUTO_INCREMENT COMMENT '订单ID，主键',
  order_no     VARCHAR(32) NOT NULL COMMENT '订单编号，业务唯一',
  customer_id  BIGINT   NOT NULL COMMENT '客户ID，关联 customer.id',
  nanny_id     BIGINT   NULL     COMMENT '阿姨ID，关联 nanny.id；未派单时为空',
  city_id      INT      NOT NULL COMMENT '服务城市ID，关联 city.id',
  package_id   INT      NOT NULL COMMENT '服务套餐ID，关联 service_package.id',
  amount       INT      NOT NULL COMMENT '订单金额，单位：分；展示需除以100',
  status       TINYINT  NOT NULL DEFAULT 0 COMMENT '订单状态：0待付款 1已付款 2服务中 3已完成 9已取消',
  service_start DATE    NULL     COMMENT '服务开始日期，未派单时为空',
  service_end   DATE    NULL     COMMENT '服务结束日期，未派单时为空',
  created_at   DATETIME NOT NULL COMMENT '下单时间',
  paid_at      DATETIME NULL     COMMENT '支付完成时间，未支付为空',
  PRIMARY KEY (id),
  UNIQUE KEY uk_order_no (order_no),
  KEY idx_city_created (city_id, created_at),
  KEY idx_status (status),
  KEY idx_customer (customer_id),
  KEY idx_nanny (nanny_id),
  KEY idx_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='订单主表：核心事实表，记录下单、支付、服务状态；金额单位为分；【业务口径】统计订单量需排除 status=9（已取消）；成交额=sum(amount)/100 且排除 status=9；客单价=成交额/有效订单数';

-- -------------------------------------------------------------
-- 7. 合同（一单一合同，1:1）
-- -------------------------------------------------------------
DROP TABLE IF EXISTS contract;
CREATE TABLE contract (
  id          BIGINT      NOT NULL AUTO_INCREMENT COMMENT '合同ID，主键',
  contract_no VARCHAR(32) NOT NULL COMMENT '合同编号',
  order_id    BIGINT      NOT NULL COMMENT '订单ID，关联 orders.id，一对一',
  amount      INT         NOT NULL COMMENT '合同金额，单位：分',
  sign_date   DATE        NOT NULL COMMENT '签订日期',
  status      TINYINT     NOT NULL DEFAULT 1 COMMENT '合同状态：0作废 1生效 2已到期',
  PRIMARY KEY (id),
  UNIQUE KEY uk_order (order_id),
  KEY idx_sign (sign_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='合同表：与订单一对一，一个订单最多一份合同；用于签约率分析；签约率=有合同的订单数/有效订单数';

-- -------------------------------------------------------------
-- 8. 支付流水（一单可多次支付，1:N）
-- -------------------------------------------------------------
DROP TABLE IF EXISTS payment;
CREATE TABLE payment (
  id         BIGINT      NOT NULL AUTO_INCREMENT COMMENT '支付流水ID，主键',
  pay_no     VARCHAR(32) NOT NULL COMMENT '支付流水号',
  order_id   BIGINT      NOT NULL COMMENT '订单ID，关联 orders.id，一对多',
  amount     INT         NOT NULL COMMENT '本次支付金额，单位：分',
  pay_type   VARCHAR(20) NOT NULL COMMENT '支付方式：微信/支付宝/银行卡/现金/对公转账',
  status     TINYINT     NOT NULL DEFAULT 1 COMMENT '支付状态：0失败 1成功 2已退款',
  paid_at    DATETIME    NOT NULL COMMENT '支付时间',
  PRIMARY KEY (id),
  KEY idx_order (order_id),
  KEY idx_paid (paid_at),
  KEY idx_type (pay_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='支付流水表：一个订单可能分多次支付（定金+尾款），与 orders 是一对多；【坑】直接 JOIN orders 统计订单量会重复计数，需先按 order_id 聚合；实收金额=sum(amount) where status=1';

-- -------------------------------------------------------------
-- 9. 退款
-- -------------------------------------------------------------
DROP TABLE IF EXISTS refund;
CREATE TABLE refund (
  id          BIGINT      NOT NULL AUTO_INCREMENT COMMENT '退款ID，主键',
  order_id    BIGINT      NOT NULL COMMENT '订单ID，关联 orders.id',
  amount      INT         NOT NULL COMMENT '退款金额，单位：分',
  reason      VARCHAR(50) NOT NULL COMMENT '退款原因：服务不满意/阿姨爽约/客户取消/重复下单/其他',
  status      TINYINT     NOT NULL DEFAULT 1 COMMENT '退款状态：0处理中 1已退款 2已驳回',
  created_at  DATETIME    NOT NULL COMMENT '退款申请时间',
  finished_at DATETIME    NULL     COMMENT '退款完成时间，未完成为空',
  PRIMARY KEY (id),
  KEY idx_order (order_id),
  KEY idx_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='退款表：订单退款记录；退款率=已退款订单数(status=1)/有效订单数；退款金额单位为分';

-- -------------------------------------------------------------
-- 10. 客服工单
-- -------------------------------------------------------------
DROP TABLE IF EXISTS ticket;
CREATE TABLE ticket (
  id          BIGINT      NOT NULL AUTO_INCREMENT COMMENT '工单ID，主键',
  customer_id BIGINT      NOT NULL COMMENT '客户ID，关联 customer.id',
  order_id    BIGINT      NULL     COMMENT '关联订单ID，关联 orders.id；咨询类工单可为空',
  type        VARCHAR(20) NOT NULL COMMENT '工单类型：投诉/咨询/售后/建议',
  priority    TINYINT     NOT NULL DEFAULT 2 COMMENT '优先级：1低 2中 3高 4紧急',
  status      TINYINT     NOT NULL DEFAULT 0 COMMENT '工单状态：0待处理 1处理中 2已解决 3已关闭',
  created_at  DATETIME    NOT NULL COMMENT '工单创建时间',
  solved_at   DATETIME    NULL     COMMENT '解决时间，未解决为空',
  PRIMARY KEY (id),
  KEY idx_customer (customer_id),
  KEY idx_order (order_id),
  KEY idx_type_status (type, status),
  KEY idx_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='客服工单表：客户投诉与咨询记录；投诉率=type为投诉的工单数/有效订单数；平均处理时长=solved_at减created_at，仅统计已解决工单';

-- -------------------------------------------------------------
-- 11. 发票
-- -------------------------------------------------------------
DROP TABLE IF EXISTS invoice;
CREATE TABLE invoice (
  id         BIGINT      NOT NULL AUTO_INCREMENT COMMENT '发票ID，主键',
  invoice_no VARCHAR(32) NOT NULL COMMENT '发票号码',
  order_id   BIGINT      NOT NULL COMMENT '订单ID，关联 orders.id',
  type       VARCHAR(20) NOT NULL COMMENT '发票类型：普票/专票/电子发票',
  amount     INT         NOT NULL COMMENT '开票金额，单位：分',
  status     TINYINT     NOT NULL DEFAULT 1 COMMENT '开票状态：0申请中 1已开具 2已作废',
  issued_at  DATETIME    NULL     COMMENT '开票时间，未开具为空',
  PRIMARY KEY (id),
  KEY idx_order (order_id),
  KEY idx_type (type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='发票表：订单开票记录；用于开票率、专票占比等有条件聚合；开票率=已开具发票订单数/有效订单数；金额单位为分';

-- -------------------------------------------------------------
-- 12. 评价
-- -------------------------------------------------------------
DROP TABLE IF EXISTS review;
CREATE TABLE review (
  id         BIGINT       NOT NULL AUTO_INCREMENT COMMENT '评价ID，主键',
  order_id   BIGINT       NOT NULL COMMENT '订单ID，关联 orders.id',
  nanny_id   BIGINT       NULL     COMMENT '被评价阿姨ID，关联 nanny.id；未派单为空',
  score      TINYINT      NOT NULL COMMENT '评分，1-5分整数',
  content    VARCHAR(500) NULL     COMMENT '评价内容，可为空',
  created_at DATETIME     NOT NULL COMMENT '评价时间',
  PRIMARY KEY (id),
  KEY idx_order (order_id),
  KEY idx_nanny_score (nanny_id, score),
  KEY idx_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='评价表：客户对服务的打分与评价；差评定义为 score<=2；差评率=差评数/总评价数；平均评分=avg(score)';

SET FOREIGN_KEY_CHECKS = 1;