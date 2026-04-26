---
tags: [工作流设计, 工程实践, AI应用]
created_date: 2026-03-30
updated_date: 2026-03-30
concept_type: 方法论
weight: 8
source: AI能做好一个复杂项目吗
---

# 人机协同工程工作流

## 定义
一套将AI定位为“无判断力超级实习生”的标准化协作流程。人类负责架构设计、任务拆分、关键决策与质量把关，AI负责代码草稿、测试用例生成与文档补全。

## 核心要点
- **角色定位重构**: 放弃“一键交付”思维，建立“人类指挥+AI执行”的流水线模式
- **分段验证机制**: 每个模块实现后必须经过人工逐行审查，确保逻辑透明且符合全局规范
- **闭环反馈设计**: 利用AI强化单元测试覆盖与边界探测，但Debug阶段必须由人类主导根因分析后再交由AI修复

## 为什么重要
提供可落地的AI集成路径。该工作流平衡了效率与可控性，防止上下文丢失导致的系统碎片化，保障项目长期可维护性。

## 相关概念
- [[react_agent_loop]] - 借鉴观察-思考-行动循环构建结构化迭代节奏
- [[mcp_protocol_standard]] - 标准化接口便于人类在不同AI工具间切换验证
- [[index]] - 知识沉淀需建立可追溯的版本索引体系

## 相关概念

- [[incremental_wiki_compilation]]

## 相关概念

- [[maintenance_friction_elimination]]

## 相关概念

- [[llm_editor_paradigm]]

## 相关概念

- [[dynamic_consistency_verification]]

## 相关概念

- [[RAG核心流水线]]
