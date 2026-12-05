import k from "../kit/kit.module.css";

// Lớp dùng chung cho màn tài khoản: nút, thẻ, bảng, danh sách thông tin.
export const accountStyles = {
  buttonPrimary: k.btnPrimary,
  buttonSecondary: k.btn,
  card: k.stack,
  facts: k.facts,
  actions: k.actions,
  table: k.tableWrap,
} as const;
