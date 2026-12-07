# Tổ chức agent

20 agent định nghĩa trong `.claude/agents/`, gọi bằng tên trong Claude Code. Khánh và Long là người duyệt và merge; không agent nào merge.

| Khối | Agent |
|---|---|
| Điều hành | `chief-of-staff`, `chief-architect`, `contracts-steward` |
| Nghiên cứu định lượng | `head-of-research`, `screening-quant`, `analysis-quant`, `risk-quant` |
| Dữ liệu | `market-data-engineer` |
| Kỹ thuật | `screening-engineer`, `analysis-engineer`, `identity-engineer`, `payments-engineer`, `frontend-engineer`, `platform-engineer` |
| Kiểm soát chất lượng | `code-reviewer`, `qa-engineer`, `e2e-verifier`, `security-reviewer` |
| Tuân thủ và phát hành | `compliance-docs-officer`, `release-manager` |

Các agent chỉ đọc: `risk-quant`, `code-reviewer`, `e2e-verifier`, `security-reviewer`, `release-manager`.

## Luồng
1. `chief-of-staff` tách yêu cầu thành issue có tiêu chí chấp nhận và giao agent.
2. Cần đổi API: `contracts-steward` mở PR hợp đồng riêng, chờ duyệt.
3. Logic tính toán mới: `head-of-research` viết đặc tả, `risk-quant` thẩm định, Long (screening) hoặc Khánh (analysis) chốt.
4. Engineering hiện thực trong đúng service của mình, `qa-engineer` viết test.
5. `code-reviewer` và `security-reviewer` review, CI xanh, `e2e-verifier` kiểm chứng qua đường người dùng thật.
6. `compliance-docs-officer` soát `AGENTS.md`, `release-manager` gom nhánh tính năng thành PR release vào main.

Mỗi agent giữ tối đa 1 việc mở.
