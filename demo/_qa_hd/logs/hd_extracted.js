
"use strict";

/* ============================================================
   内置示例（示例/虚构）：base64 编码的 demo/sample.sif 与 demo/sample_ai.sif
   占位符在实现阶段由磁盘文件注入；此处仅作字符串常量，绝无网络请求。
   ============================================================ */
var DEMOS = {
  sample: "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAABOElEQVR42u3YPQrCQBAF4JzPo3gIT+BFbDyFhbYBIRaCWIiIEhAhYGUgEJbExP2ZmZ2ND15jis37yGxWkj2v+6STAQCAKsD5mI/8/HpFNaBzhbw9ywiNNE4AgBHCCGGEMEI4iX3yuBSuiQ8Yaracz4bCgfEBvKvSpq5N2nUO+UYOQNW+YxAdIfInIL0HzCkK3wPe8xMEMOPxFqpLm4kMcE2nPQAAhAOq171N8gAnhl6AJQMA6k3savD/N0oI6C8+KcC4QSnA/iEAAMA090BibyGzZZLnwNAxzHgSA/AbwP5hiw8g92mRBBDz26gKwHa18A4JIKRAnX8FlLdTHRJAs5QEoLmTGUKAGXpA/x4CIQMUu3WskD0Bte3d9oC26kFvobilyc4BGyfr+uwAgQAAAAAAAAAAADHzAa10ftIED6IhAAAAAElFTkSuQmCCiVNJRg0KGgoAAAwpeyJzY2hlbWFfdmVyc2lvbiI6IjEuMC4wIiwic2VtYW50aWNfaWQiOiJhMWIyYzNkNC0wMDAwLTQwMDAtODAwMC0wMDAwMDAwMDAwMDIiLCJwcm92ZW5hbmNlIjp7InBpcGVsaW5lX25hbWUiOiJb56S65L6LL+iZmuaehF0gc2lmLWRlbW8tcGlwZWxpbmUiLCJwaXBlbGluZV92ZXJzaW9uIjoiMS4wLjAiLCJyZWNvZ25pdGlvbl90aW1lIjoiMjAyNi0xMi0xMFQwNTowNTo1MiswODowMCIsImdsb2JhbF9jb25maWRlbmNlX3RocmVzaG9sZCI6MC41LCJtb2RlbHMiOlt7Im5hbWUiOiJb56S65L6LL+iZmuaehF0gZGVtby1jYXB0aW9uLW1vZGVsIiwidmVyc2lvbiI6ImV4YW1wbGUtb25seSIsInRhc2siOiJjYXB0aW9uIiwiY29uZmlkZW5jZV90aHJlc2hvbGQiOjAuNX0seyJuYW1lIjoiW+ekuuS+iy/omZrmnoRdIGRlbW8tZGV0ZWN0aW9uLW1vZGVsIiwidmVyc2lvbiI6ImV4YW1wbGUtb25seSIsInRhc2siOiJkZXRlY3Rpb24iLCJjb25maWRlbmNlX3RocmVzaG9sZCI6MC41fSx7Im5hbWUiOiJb56S65L6LL+iZmuaehF0gZGVtby1vY3ItbW9kZWwiLCJ2ZXJzaW9uIjoiZXhhbXBsZS1vbmx5IiwidGFzayI6Im9jciIsImNvbmZpZGVuY2VfdGhyZXNob2xkIjowLjZ9XX0sImltYWdlX3JlZiI6eyJ3aWR0aCI6NjQsImhlaWdodCI6NjQsImZvcm1hdCI6InBuZyIsInNoYTI1NiI6IjYyMmNiZDhkZTFkYzUyM2YxMjg1MjA2ZTYxNmY5Njk0ODI0ZmQzYmVlYTU3MGE3NzdjOGMxMWM5ZWJmYzcwOGUiLCJ1cmkiOiJkZW1vL2Jhc2UucG5nIn0sImNhcHRpb24iOnsic2hvcnQiOiLkuIDlj6rnmb3oibLpmbbnk7fmna/mlL7lnKjmnKjmoYzkuIrvvIzmna/nop/nm7jooazvvIzmna/lj6PljYfotbfng63msJQiLCJkZXRhaWxlZCI6IlvnpLrkvosv6Jma5p6EXSDlrqTlhoXmoYzpnaLlnLrmma/vvJrkuIDlj6rnmb3oibLpmbbnk7fmna/lsYXkuK3mlL7lnKjmtYXmnKjoibLmoYzpnaLkuIrvvIzkuIvmlrnmnInkuIDlj6rmtYXoibLmna/nop/vvIzlj7PkvqfmmK/njq/lvaLmna/miorvvIzmna/lj6Plj6/op4Hppa7lk4HmtrLpnaLvvIzkuIrmlrnkuInnvJXng63msJTjgILmnKzlm77nlLHmoIflh4blupPku6PnoIHnu5jliLbvvIzkuI3lrZjlnKjnnJ/lrp7mi43mkYTlr7nosaHjgIIiLCJ0YWdzIjpbImluZG9vciIsImN1cCIsInRhYmxlIiwic2F1Y2VyIiwic3RlYW0iXSwiY29uZmlkZW5jZSI6MC45M30sIm9iamVjdHMiOlt7ImlkIjoib2JqLWN1cC0wMSIsImNhdGVnb3J5IjoiY3VwIiwiY29uZmlkZW5jZSI6MC45NSwiYmJveF8yZCI6eyJmb3JtYXQiOiJ4eXh5IiwiY29vcmRzX25vcm0iOlswLjEsMC4xMSwwLjg1LDAuNzNdLCJjb29yZHNfcHgiOls2LDcsNTUsNDddfSwiYXR0cmlidXRlcyI6WyJjZXJhbWljIiwid2hpdGUiLCJ3aXRoX2hhbmRsZSJdfSx7ImlkIjoib2JqLXRhYmxlLTAxIiwiY2F0ZWdvcnkiOiJ0YWJsZSIsImNvbmZpZGVuY2UiOjAuODksImJib3hfMmQiOnsiZm9ybWF0IjoieHl4eSIsImNvb3Jkc19ub3JtIjpbMC4wLDAuNjcsMS4wLDEuMF0sImNvb3Jkc19weCI6WzAsNDMsNjMsNjNdfX0seyJpZCI6Im9iai1zYXVjZXItMDEiLCJjYXRlZ29yeSI6InNhdWNlciIsImNvbmZpZGVuY2UiOjAuODIsImJib3hfMmQiOnsiZm9ybWF0IjoieHl4eSIsImNvb3Jkc19ub3JtIjpbMC4xNywwLjY5LDAuOCwwLjgxXSwiY29vcmRzX3B4IjpbMTEsNDQsNTEsNTJdfX1dLCJvY3IiOnsiZGV0ZWN0ZWRfbGFuZ3VhZ2VzIjpbImVuIiwiemgtQ04iXSwidGV4dHMiOlt7ImlkIjoidHh0LTAxIiwiY29udGVudCI6Ik1VRyIsImxhbmd1YWdlIjoiZW4iLCJjb25maWRlbmNlIjowLjkxLCJiYm94XzJkIjp7ImZvcm1hdCI6Inh5eHkiLCJjb29yZHNfbm9ybSI6WzAuMywwLjM0LDAuNSwwLjQ1XSwiY29vcmRzX3B4IjpbMTksMjIsMzIsMjldfSwidGV4dF90eXBlIjoibGFiZWwifSx7ImlkIjoidHh0LTAyIiwiY29udGVudCI6Iuadr+WtkCIsImxhbmd1YWdlIjoiemgtQ04iLCJjb25maWRlbmNlIjowLjg4LCJiYm94XzJkIjp7ImZvcm1hdCI6Inh5eHkiLCJjb29yZHNfbm9ybSI6WzAuMzUsMC41LDAuNTUsMC42MV0sImNvb3Jkc19weCI6WzIyLDMyLDM1LDM5XX0sInRleHRfdHlwZSI6ImxhYmVsIn1dfSwidmlzdWFsX3N0eWxlIjp7ImRvbWluYW50X2NvbG9ycyI6W3siaGV4IjoiI0YyRThENSIsIm5hbWUiOiJ3YXJtX2NyZWFtIiwicHJvcG9ydGlvbiI6MC4zNH0seyJoZXgiOiIjRkFGN0VGIiwibmFtZSI6ImNlcmFtaWNfd2hpdGUiLCJwcm9wb3J0aW9uIjowLjI2fSx7ImhleCI6IiNDOEE5N0UiLCJuYW1lIjoid2FybV9iZWlnZSIsInByb3BvcnRpb24iOjAuMjR9LHsiaGV4IjoiIzhDNkE0QSIsIm5hbWUiOiJiZXZlcmFnZV9icm93biIsInByb3BvcnRpb24iOjAuMTZ9XSwiY29sb3Jfc3BhY2UiOiJzUkdCIiwiY2F0ZWdvcnkiOiJpbGx1c3RyYXRpb24iLCJtb29kIjpbImNvenkiLCJjYWxtIl0sImxpZ2h0aW5nIjoiZGF5bGlnaHQiLCJ0b25lIjoid2FybSIsImNvbmZpZGVuY2UiOjAuOH0sInNwYXRpYWxfcmVsYXRpb25zIjpbeyJzdWJqZWN0X2lkIjoib2JqLWN1cC0wMSIsInByZWRpY2F0ZSI6Im9uIiwib2JqZWN0X2lkIjoib2JqLXNhdWNlci0wMSIsImNvbmZpZGVuY2UiOjAuOTJ9LHsic3ViamVjdF9pZCI6Im9iai1jdXAtMDEiLCJwcmVkaWNhdGUiOiJhYm92ZSIsIm9iamVjdF9pZCI6Im9iai10YWJsZS0wMSIsImNvbmZpZGVuY2UiOjAuOTN9XSwiZGVwdGgiOnsiZGVwdGhfb3JkZXIiOlsib2JqLWN1cC0wMSIsIm9iai1zYXVjZXItMDEiLCJvYmotdGFibGUtMDEiXSwibWV0aG9kIjoibW9ub2N1bGFyX2VzdGltYXRpb24iLCJjb25maWRlbmNlIjowLjd9LCJleHRlbnNpb25zIjp7InhfZGVtb19ub3RpY2UiOnsiZGF0YV9zdGF0dXMiOiLnpLrkvosv6Jma5p6EIiwibm90ZSI6IuacrOivreS5ieWxguaJgOacieivhuWIq+Wtl+aute+8iOexu+WIqy/lnZDmoIcv572u5L+h5bqmL09DUiDmloflrZcv6aKc6ImyL+WFs+ezuy/po47moLzvvInlnYfkuLrnpLrkvosv6Jma5p6E77yM5LuF5ryU56S6IFNJRiB2MSDmoLzlvI/kuI7or7vlj5bmtYHnqIvvvIzkuI3ku6Pooajku7vkvZXnnJ/lrp4gQUkg6K+G5Yir57uT5p6c44CCIiwidGltZV9zb3VyY2UiOiJzaGVsbCBkYXRlIC1Jc2Vjb25kcyJ9fX1JxZTm",
  sample_ai: "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAABOElEQVR42u3YPQrCQBAF4JzPo3gIT+BFbDyFhbYBIRaCWIiIEhAhYGUgEJbExP2ZmZ2ND15jis37yGxWkj2v+6STAQCAKsD5mI/8/HpFNaBzhbw9ywiNNE4AgBHCCGGEMEI4iX3yuBSuiQ8Yaracz4bCgfEBvKvSpq5N2nUO+UYOQNW+YxAdIfInIL0HzCkK3wPe8xMEMOPxFqpLm4kMcE2nPQAAhAOq171N8gAnhl6AJQMA6k3savD/N0oI6C8+KcC4QSnA/iEAAMA090BibyGzZZLnwNAxzHgSA/AbwP5hiw8g92mRBBDz26gKwHa18A4JIKRAnX8FlLdTHRJAs5QEoLmTGUKAGXpA/x4CIQMUu3WskD0Bte3d9oC26kFvobilyc4BGyfr+uwAgQAAAAAAAAAAADHzAa10ftIED6IhAAAAAElFTkSuQmCCiVNJRg0KGgoAABGFeyJzY2hlbWFfdmVyc2lvbiI6IjEuMC4wIiwic2VtYW50aWNfaWQiOiJhMWIyYzNkNC0wMDAwLTQwMDAtODAwMC0wMDAwMDAwMDAwMDIiLCJwcm92ZW5hbmNlIjp7InBpcGVsaW5lX25hbWUiOiJb56S65L6LL+iZmuaehF0gc2lmLWRlbW8tcGlwZWxpbmUiLCJwaXBlbGluZV92ZXJzaW9uIjoiMS4wLjAiLCJyZWNvZ25pdGlvbl90aW1lIjoiMjAyNi0xMi0xMFQwNTowNTo1MiswODowMCIsImdsb2JhbF9jb25maWRlbmNlX3RocmVzaG9sZCI6MC41LCJtb2RlbHMiOlt7Im5hbWUiOiJb56S65L6LL+iZmuaehF0gZGVtby1jYXB0aW9uLW1vZGVsIiwidmVyc2lvbiI6ImV4YW1wbGUtb25seSIsInRhc2siOiJjYXB0aW9uIiwiY29uZmlkZW5jZV90aHJlc2hvbGQiOjAuNX0seyJuYW1lIjoiW+ekuuS+iy/omZrmnoRdIGRlbW8tZGV0ZWN0aW9uLW1vZGVsIiwidmVyc2lvbiI6ImV4YW1wbGUtb25seSIsInRhc2siOiJkZXRlY3Rpb24iLCJjb25maWRlbmNlX3RocmVzaG9sZCI6MC41fSx7Im5hbWUiOiJb56S65L6LL+iZmuaehF0gZGVtby1vY3ItbW9kZWwiLCJ2ZXJzaW9uIjoiZXhhbXBsZS1vbmx5IiwidGFzayI6Im9jciIsImNvbmZpZGVuY2VfdGhyZXNob2xkIjowLjZ9XX0sImltYWdlX3JlZiI6eyJ3aWR0aCI6NjQsImhlaWdodCI6NjQsImZvcm1hdCI6InBuZyIsInNoYTI1NiI6IjYyMmNiZDhkZTFkYzUyM2YxMjg1MjA2ZTYxNmY5Njk0ODI0ZmQzYmVlYTU3MGE3NzdjOGMxMWM5ZWJmYzcwOGUiLCJ1cmkiOiJkZW1vL2Jhc2UucG5nIn0sImNhcHRpb24iOnsic2hvcnQiOiLkuIDlj6rnmb3oibLpmbbnk7fmna/mlL7lnKjmnKjmoYzkuIrvvIzmna/nop/nm7jooazvvIzmna/lj6PljYfotbfng63msJQiLCJkZXRhaWxlZCI6IlvnpLrkvosv6Jma5p6EXSDlrqTlhoXmoYzpnaLlnLrmma/vvJrkuIDlj6rnmb3oibLpmbbnk7fmna/lsYXkuK3mlL7lnKjmtYXmnKjoibLmoYzpnaLkuIrvvIzkuIvmlrnmnInkuIDlj6rmtYXoibLmna/nop/vvIzlj7PkvqfmmK/njq/lvaLmna/miorvvIzmna/lj6Plj6/op4Hppa7lk4HmtrLpnaLvvIzkuIrmlrnkuInnvJXng63msJTjgILmnKzlm77nlLHmoIflh4blupPku6PnoIHnu5jliLbvvIzkuI3lrZjlnKjnnJ/lrp7mi43mkYTlr7nosaHjgIIiLCJ0YWdzIjpbImluZG9vciIsImN1cCIsInRhYmxlIiwic2F1Y2VyIiwic3RlYW0iXSwiY29uZmlkZW5jZSI6MC45M30sIm9iamVjdHMiOlt7ImlkIjoib2JqLWN1cC0wMSIsImNhdGVnb3J5IjoiY3VwIiwiY29uZmlkZW5jZSI6MC45NSwiYmJveF8yZCI6eyJmb3JtYXQiOiJ4eXh5IiwiY29vcmRzX25vcm0iOlswLjEsMC4xMSwwLjg1LDAuNzNdLCJjb29yZHNfcHgiOls2LDcsNTUsNDddfSwiYXR0cmlidXRlcyI6WyJjZXJhbWljIiwid2hpdGUiLCJ3aXRoX2hhbmRsZSJdfSx7ImlkIjoib2JqLXRhYmxlLTAxIiwiY2F0ZWdvcnkiOiJ0YWJsZSIsImNvbmZpZGVuY2UiOjAuODksImJib3hfMmQiOnsiZm9ybWF0IjoieHl4eSIsImNvb3Jkc19ub3JtIjpbMC4wLDAuNjcsMS4wLDEuMF0sImNvb3Jkc19weCI6WzAsNDMsNjMsNjNdfX0seyJpZCI6Im9iai1zYXVjZXItMDEiLCJjYXRlZ29yeSI6InNhdWNlciIsImNvbmZpZGVuY2UiOjAuODIsImJib3hfMmQiOnsiZm9ybWF0IjoieHl4eSIsImNvb3Jkc19ub3JtIjpbMC4xNywwLjY5LDAuOCwwLjgxXSwiY29vcmRzX3B4IjpbMTEsNDQsNTEsNTJdfX1dLCJvY3IiOnsiZGV0ZWN0ZWRfbGFuZ3VhZ2VzIjpbImVuIiwiemgtQ04iXSwidGV4dHMiOlt7ImlkIjoidHh0LTAxIiwiY29udGVudCI6Ik1VRyIsImxhbmd1YWdlIjoiZW4iLCJjb25maWRlbmNlIjowLjkxLCJiYm94XzJkIjp7ImZvcm1hdCI6Inh5eHkiLCJjb29yZHNfbm9ybSI6WzAuMywwLjM0LDAuNSwwLjQ1XSwiY29vcmRzX3B4IjpbMTksMjIsMzIsMjldfSwidGV4dF90eXBlIjoibGFiZWwifSx7ImlkIjoidHh0LTAyIiwiY29udGVudCI6Iuadr+WtkCIsImxhbmd1YWdlIjoiemgtQ04iLCJjb25maWRlbmNlIjowLjg4LCJiYm94XzJkIjp7ImZvcm1hdCI6Inh5eHkiLCJjb29yZHNfbm9ybSI6WzAuMzUsMC41LDAuNTUsMC42MV0sImNvb3Jkc19weCI6WzIyLDMyLDM1LDM5XX0sInRleHRfdHlwZSI6ImxhYmVsIn1dfSwidmlzdWFsX3N0eWxlIjp7ImRvbWluYW50X2NvbG9ycyI6W3siaGV4IjoiI0YyRThENSIsIm5hbWUiOiJ3YXJtX2NyZWFtIiwicHJvcG9ydGlvbiI6MC4zNH0seyJoZXgiOiIjRkFGN0VGIiwibmFtZSI6ImNlcmFtaWNfd2hpdGUiLCJwcm9wb3J0aW9uIjowLjI2fSx7ImhleCI6IiNDOEE5N0UiLCJuYW1lIjoid2FybV9iZWlnZSIsInByb3BvcnRpb24iOjAuMjR9LHsiaGV4IjoiIzhDNkE0QSIsIm5hbWUiOiJiZXZlcmFnZV9icm93biIsInByb3BvcnRpb24iOjAuMTZ9XSwiY29sb3Jfc3BhY2UiOiJzUkdCIiwiY2F0ZWdvcnkiOiJpbGx1c3RyYXRpb24iLCJtb29kIjpbImNvenkiLCJjYWxtIl0sImxpZ2h0aW5nIjoiZGF5bGlnaHQiLCJ0b25lIjoid2FybSIsImNvbmZpZGVuY2UiOjAuOH0sInNwYXRpYWxfcmVsYXRpb25zIjpbeyJzdWJqZWN0X2lkIjoib2JqLWN1cC0wMSIsInByZWRpY2F0ZSI6Im9uIiwib2JqZWN0X2lkIjoib2JqLXNhdWNlci0wMSIsImNvbmZpZGVuY2UiOjAuOTJ9LHsic3ViamVjdF9pZCI6Im9iai1jdXAtMDEiLCJwcmVkaWNhdGUiOiJhYm92ZSIsIm9iamVjdF9pZCI6Im9iai10YWJsZS0wMSIsImNvbmZpZGVuY2UiOjAuOTN9XSwiZGVwdGgiOnsiZGVwdGhfb3JkZXIiOlsib2JqLWN1cC0wMSIsIm9iai1zYXVjZXItMDEiLCJvYmotdGFibGUtMDEiXSwibWV0aG9kIjoibW9ub2N1bGFyX2VzdGltYXRpb24iLCJjb25maWRlbmNlIjowLjd9LCJleHRlbnNpb25zIjp7InhfZGVtb19ub3RpY2UiOnsiZGF0YV9zdGF0dXMiOiLnpLrkvosv6Jma5p6EIiwibm90ZSI6IuacrOivreS5ieWxguaJgOacieivhuWIq+Wtl+aute+8iOexu+WIqy/lnZDmoIcv572u5L+h5bqmL09DUiDmloflrZcv6aKc6ImyL+WFs+ezuy/po47moLzvvInlnYfkuLrnpLrkvosv6Jma5p6E77yM5LuF5ryU56S6IFNJRiB2MSDmoLzlvI/kuI7or7vlj5bmtYHnqIvvvIzkuI3ku6Pooajku7vkvZXnnJ/lrp4gQUkg6K+G5Yir57uT5p6c44CCIiwidGltZV9zb3VyY2UiOiJzaGVsbCBkYXRlIC1Jc2Vjb25kcyJ9LCJ4X2FpX2VuY29kaW5nIjp7InZlcnNpb24iOiIxLjAuMCIsImludGVudF90eXBlIjoiZ2VuZXJhdGlvbl9pbnRlbnQiLCJnZW5lcmF0aW9uX2ludGVudCI6eyJwcm9tcHQiOiLnpLrkvosv6Jma5p6E77ya5LiA5Y+q55m96Imy6Zm255O35p2v5pS+5Zyo5pyo5qGM5LiK77yM5p2v56Kf55u46KGs77yM5p2v5Y+j5Y2H6LW354Ot5rCU77yM5pqW5YWJ6IO254mH6LSo5oSf77yM5rWF5pmv5rexIiwibmVnYXRpdmVfcHJvbXB0Ijoi56S65L6LL+iZmuaehO+8muaooeeziu+8jOeVuOW9ou+8jOWkmuS9meiCouS9k++8jOawtOWNsCIsInNlZWQiOjEyMzQ1Njc4OSwibW9kZWwiOnsibmFtZSI6IuekuuS+iy/omZrmnoQtU3RhYmxlIERpZmZ1c2lvbiBYTCIsInZlcnNpb24iOiLnpLrkvosv6Jma5p6ELTEuMC4zIn0sInNhbXBsZXIiOiLnpLrkvosv6Jma5p6ELURQTSsrIDJNIEthcnJhcyIsInN0ZXBzIjozMCwiY2ZnX3NjYWxlIjo3LjUsImdlbmVyYXRpb25fdGltZSI6IjIwMjYtMTItMTBUMDU6MDU6NTIrMDg6MDAifSwiZGVjb2RlX3Byb2ZpbGUiOnsiZGVjb2RlX2luc3RydWN0aW9uIjoi56S65L6LL+iZmuaehO+8muivu+WPluacrOWbvuivreS5ieWxgueahCBjYXB0aW9uLnNob3J0IOS4jiBvYmplY3RzW10uY2F0ZWdvcnnvvIzmjInpobrluo/mi7zmjqXkuLrkuIDlj6XkuK3mlofmj4/ov7DvvJvlj6rlgZrmlofmnKzor7vlj5bkuI7mi7zoo4XvvIzkuI3osIPnlKjku7vkvZXlpJbpg6jmnI3liqHjgIIiLCJ0YXJnZXRfbW9kZWxfcHJvbXB0Ijoi56S65L6LL+iZmuaehO+8muS9oOaYr+S4gOWQjeWbvueJh+aPj+i/sOWKqeaJi+OAguagueaNruaPkOS+m+eahOivreS5ieWxguWtl+aute+8jOi+k+WHuuS4gOautei/nui0r+eahOS4reaWh+WcuuaZr+ivtOaYju+8jOS4jeimgee8lumAoOWtl+auteS4reS4jeWtmOWcqOeahOe7huiKguOAgui+k+WFpe+8mnt7Y2FwdGlvbi5zaG9ydH1977ybe3tvYmplY3RzfX0iLCJvdXRwdXRfZXhwZWN0YXRpb24iOnsiZGVzY3JpcHRpb24iOiLnpLrkvosv6Jma5p6E77ya6L6T5Ye65LiA5q61IDIwMCDlrZfku6XlhoXnmoTkuK3mloflnLrmma/or7TmmI7vvIzkuI3mt7vliqDmnKrmoIfms6jlhoXlrrkiLCJmb3JtYXQiOiJwbGFpbl90ZXh0IiwibGFuZ3VhZ2UiOiJ6aC1DTiIsIm1heF9sZW5ndGgiOjIwMH19LCJkYXRhX3N0YXR1cyI6ImV4YW1wbGUiLCJleGFtcGxlX25vdGljZSI6IuekuuS+iy/omZrmnoTvvJrmnKzlnZflhajpg6jnlJ/miJDlj4LmlbDvvIjmj5DnpLror40v56eN5a2QL+aooeWeiy/ph4fmoLflmagv5q2l5pWwL0NGR++8ieS4juino+eggeacn+acm+Wdh+S4uue7k+aehOa8lOekuuWAvO+8jOS4jeS7o+ihqOS7u+S9leecn+WuniBBSSDnlJ/miJDorrDlvZXjgIIifX19bEESmA==",
  sample_hd: "iVBORw0KGgoAAAANSUhEUgAAAgAAAAIACAIAAAB7GkOtAAALHElEQVR42u3dMUoDQRTH4ZzPo3iInMCLpPEUKbQNCLEQxCKIKAERAlaWFu6GBPKceW8++Posw87/Vy1ZfL4+ADCghSMAEAAABAAAAQBAAAAQAAAEAAABAEAAABAAAAQAAAEAQAAAEAAABAAAAQBAAAAQAAAEAAABAEAAABAAAAQAAAEAEAAABAAAAQBAAAAQAAAEAAABAEAAYNbL02ZS1d/N8jwIAAiAACAAIAACgACAAAgAAgACIAAIAAiAACAAIAACgACAAAgAAgCG2NAjACAAAoAAIAACIAAIAAIgACAACIAAgAAgAAIAAoAACAAIAAIgACAACEOmIRYABAAEQAAQABAAAUAAQABAABAAAQABQAAEAAQAARAAEAAEQABAADD0+YdYGBAABEAABAABQAAEQAAQAARAAEAAEAABAAFAAAQABAABEAAQAARAAEAAEID+nsfQIwAgAAKAACAAAiAACAACIAAgAAiAAIAAIAACAAKAAAgACAACIAAgAAhDniEWAAQABEAAEAAQAAFAAEAAQAAQAAEAAUAABAAEAAEQABAABEAAQAAw9PmHWBgQAARAAAQAAUAABEAAEAAEQABAABAAAQABQAAEAAQAARAAEAAEQABAABCA/p7H0CMAIAACgAAgAAIgAAgAAiAAIAAIgACAACAAAgACgAAIAAgAAiAAIAAIQ54hFgAEAARAABAAEAABQABAAEAAEAABAAFAAAQABAABEAAQAARAAEAAABAAAAQAAAEAQAAAEAAABAAAAQAQADjmY7elQ95MBAABEAAQAARAAEAAEAABAAFAAAQABAABEAAQAARAABAAEAABQAAw0C3cXF+VJDAIAAIgAAKAACAAAiAACAACIAACgAAgAAIgAAgAAiAAAoAAIAACIAAIAAIgAAKAAIzh+7CfZHDpIUiPm/UkN1cAEAAEAAFAABAABAABQAAQAAQAAUAAEAAEAAFAABAABAABQAAQAB92GXryhMHNFQAEAAFAABAABAABQAAQAAQAAUAAEAAEAAFAABAABAABQAAQAAQAYcDQIwAIAAKAAAiAACAACIAACAACgAAIgAAgAAiAAAgAAoAACIAAIAAIgAAIgAAIAAKQVfQfxbRicPvkj18EAAEQAAEQAAFAAARAAARAABAAARAABAABEAABQAAQAAEQAAQAARAAAUAAEAABEAAEgJgARMs+ZFXNDXQ0N1EAEAAEAAFAABAABAABQAAQAAQAAUAAEAAEAAFAABAABAABQAAQAPoOAG21GnoBEAAEAAEQAAFAABAAARAABAABQAAQAAQAAUAAEAAEAAFAABAABAABQAAQAAQAAUAAEAAEAAFAABAABAABQAAQAAQAAUAABEAAEAABQAAEAAEQAARAABAAAUAABAABEAAEQAAQAAFAAAQAARAABEAAEAABQAAEAAEQAARAAAQAAUAABEAAEAAEQAAEAAFAAP46fL2HctMFAAFAABAABEAABAABEAAEQAAQAAFAAAQAARAABEAAEAABQAAEAAEQAARAABAAAUAA8gRAMAQAAUAABEAAEAABEAABEAABQAAEQAAEQAAQAAEQAAEQAARAABAAAUAABAABEAAEQAAQAAFAAOoGQDAEQAAQAAEQAAEQAARAAARAAAQAARAAARAAAUAABEAABEAAEAABEABHIAAIgAAIAAKAAAiAACAACIAACAACgAAIgAAgAAiAAAgAAoAACIAAIAAIgAAIAAKAAAiAACAACIAACAACgAAIgAAgAFQIwKXeZ2EQAAQAARAAAUAAEAABEAAEAAEQAAFAAARAAARAAATAGgqAAAiAAAgAAiAAAiAAAoAACIAACIAwIAD9DX2WYAgAAoAACIAAIAAIgAAIAAKAAAiAACAACIAACAACgAAIgAAgAAiAAAgAAoAACIAAIAAIQJ4AjBYGARAABEAABAABQAAEQAAQAARAAAQAAUAABEAAEAAEQAAEAAFAAARAABAABEAABAABQAB8ICYACAACIAACgAAgAAIgAAgAAiAAAoAAIAACIAAIAAIgAAKAACAAAiAACAACIAACgAAIgAAIgAAgAAIgAAIgAAiAAAiAAAgAAiAAAiAAAiAACIAACIAACAACIAACIAACgAAIgAAIgAAgAAIgAAIgAAiAAAgAAoAACIAAIAAIgAAIAAKAAAiAACAACIAACAACgAAIgAAgAAiAAAgAAoAACIAAIAAIQM6hFwAEAAEQAAFAABAAARAABAABEAABQAAQAAEQAAQAARAAAUAAEAABEAAEAAEQAAFAABAAH3wJAAKAAAiAACAACIAACAACgAAIgAAgAAiAAAgAAoAACIAAIAAIgAAIAAIgAAIgAAKAAAjAf4geylYfdgmAAAgAAiAAAoAAIAACIAAIAAIgAAKAACAAAiAACAACIAACgAAgAAIgAAgAAiAAAoAAMFIAsrMYAiAACIAACAACgAAIgAAgAAiAAAgAAoAACIAAIAAIgAAIAAKAAAiAACAACIAACAACgAAIgAAgAAiAAAgAAoAACIAAIAAIgAAIAAKAAAiAACAACIAACAACgAAIgAAgAAiAAAgAAoAAGHQBQAAEQAAEQAAQAAEQAAEQAARAAARAAARAABAAAUAABAABEAAEQAAQAAFAAAQAARAABEAAEICeA+BGCwACgAAgAAiAAAgAAoAACIAAIAAIgAAIAAIgAFZSAAQAARAABEAAEAABQAAEAAEQBgRgnpsiAAgAAoAAIAAIAAKAACAACAACgAAgAAgAAoAAIAAIAAKAACAACAACgAAgAAgAAoAAIAAIAAKAACAACAACgAAgAAgAAoAAIAAIAAKAAAiAAHD5ANytlhRmOgXgFG7KmARAABAAARAABAABQAAQAAQAAUAAEAAEAAFAABAABAABQAAQAAQAAUAAEAAEAAFAABAABAABQAAQAAQAAUAAEAAEAAFAABAABAABQAAQAAQAAeDX/u35LKZTAE5x7nvlJgoAAoAAIAAIAAKAACAACAACgAAgAAgAAoAAIAAIAAKAACAACAACMOpARzOdAhARgGiWRAAEQAAQAARAAARAAAQAARAAARAAAUAABEAABEAAEAABEAABEAAEQAAEQAAEAAEQAAEQAAFAAKoMOiAYAiAAgAAIgACAACAAAgACgAAIAAgAAiAAIAAIgACAACAAAgACIACsltv7W6AYyyYAAgACgAAIAAgAAiAAIAAC4BQEAARAAAQAEAABEABAAARAAAABEABhAAy9AAgAIAACIACAAAiAAAACIAACAAiAAAgAIAACIACAAAiAAAACIACCARh0ARAAEABjIgACAAKAAAgACAACIAAgAAiAAIAAIAACAAKAAAgACAACIDBgoBEAAQABQAAEAAQAARAAEAABQABAAAQAAQABEAAEAARAABAAEAABgCrhdDIIAAgACAAIAAgACAAIAAgACAAIAAgACAAIAAgACAAAAgCAAAAgAAAIAAACAIAAACAAAAgAAAIAgAAAIAAACAAAAgCAAAAgAAAC4AgABAAAAQBAAAAQAAAEAAABAEAAABAAAAQAAAEAQAAAEAAABAAAAQBAAAAQAAAEAAABAEAAABAAAAQAAAEAQAAABAAAAQBAAAAQAAAEAAABAEAAABAAAAQAAAEAQAAAEAAABAAAAQBAAAAQAAAEAAABAEAAABAAAAQAAAEAQAAABMApAAgAAAIAgAAAIAAACAAAAgCAAAAgAAAIAAACAIAAACAAAAgAAAIAgAAAIAAACAAAAgCAAAAgAAAIAAACAIAAAAgAAIP5ARbfthIQgec7AAAAAElFTkSuQmCCiVNJRg0KGgoAAA2VeyJzY2hlbWFfdmVyc2lvbiI6IjEuMC4wIiwic2VtYW50aWNfaWQiOiJhMWIyYzNkNC0wMDAwLTQwMDAtODAwMC0wMDAwMDAwMDAwMDIiLCJwcm92ZW5hbmNlIjp7InBpcGVsaW5lX25hbWUiOiJb56S65L6LL+iZmuaehF0gc2lmLWRlbW8tcGlwZWxpbmUiLCJwaXBlbGluZV92ZXJzaW9uIjoiMS4wLjAiLCJyZWNvZ25pdGlvbl90aW1lIjoiMjAyNi0xMi0xMFQwNTowNTo1MiswODowMCIsImdsb2JhbF9jb25maWRlbmNlX3RocmVzaG9sZCI6MC41LCJtb2RlbHMiOlt7Im5hbWUiOiJb56S65L6LL+iZmuaehF0gZGVtby1jYXB0aW9uLW1vZGVsIiwidmVyc2lvbiI6ImV4YW1wbGUtb25seSIsInRhc2siOiJjYXB0aW9uIiwiY29uZmlkZW5jZV90aHJlc2hvbGQiOjAuNX0seyJuYW1lIjoiW+ekuuS+iy/omZrmnoRdIGRlbW8tZGV0ZWN0aW9uLW1vZGVsIiwidmVyc2lvbiI6ImV4YW1wbGUtb25seSIsInRhc2siOiJkZXRlY3Rpb24iLCJjb25maWRlbmNlX3RocmVzaG9sZCI6MC41fSx7Im5hbWUiOiJb56S65L6LL+iZmuaehF0gZGVtby1vY3ItbW9kZWwiLCJ2ZXJzaW9uIjoiZXhhbXBsZS1vbmx5IiwidGFzayI6Im9jciIsImNvbmZpZGVuY2VfdGhyZXNob2xkIjowLjZ9XX0sImltYWdlX3JlZiI6eyJ3aWR0aCI6NTEyLCJoZWlnaHQiOjUxMiwiZm9ybWF0IjoicG5nIiwic2hhMjU2IjoiNTllY2RkMGU5YTZkMzVmNWYyZDVmNWVjMDZiYjBlYTg5NmUzNDlmODExNzQ5MDU1NTNmNDAyMDNhZjQyNTg0YyIsInVyaSI6ImRlbW8vYmFzZTUxMi5wbmcifSwiY2FwdGlvbiI6eyJzaG9ydCI6IuS4gOWPqueZveiJsumZtueTt+adr+aUvuWcqOacqOahjOS4iu+8jOadr+ein+ebuOihrO+8jOadr+WPo+WNh+i1t+eDreawlCIsImRldGFpbGVkIjoiW+ekuuS+iy/omZrmnoRdIOWupOWGheahjOmdouWcuuaZr++8muS4gOWPqueZveiJsumZtueTt+adr+WxheS4reaUvuWcqOa1heacqOiJsuahjOmdouS4iu+8jOS4i+aWueacieS4gOWPqua1heiJsuadr+ein++8jOWPs+S+p+aYr+eOr+W9ouadr+aKiu+8jOadr+WPo+WPr+ingemlruWTgea2sumdou+8jOS4iuaWueS4iee8leeDreawlOOAguacrOWbvueUseagh+WHhuW6k+S7o+eggee7mOWItu+8jOS4jeWtmOWcqOecn+WunuaLjeaRhOWvueixoeOAgiIsInRhZ3MiOlsiaW5kb29yIiwiY3VwIiwidGFibGUiLCJzYXVjZXIiLCJzdGVhbSJdLCJjb25maWRlbmNlIjowLjkzfSwib2JqZWN0cyI6W3siaWQiOiJvYmotY3VwLTAxIiwiY2F0ZWdvcnkiOiJjdXAiLCJjb25maWRlbmNlIjowLjk1LCJiYm94XzJkIjp7ImZvcm1hdCI6Inh5eHkiLCJjb29yZHNfbm9ybSI6WzAuMSwwLjExLDAuODUsMC43M10sImNvb3Jkc19weCI6WzQ4LDU2LDQ0MCwzNzZdfSwiYXR0cmlidXRlcyI6WyJjZXJhbWljIiwid2hpdGUiLCJ3aXRoX2hhbmRsZSJdfSx7ImlkIjoib2JqLXRhYmxlLTAxIiwiY2F0ZWdvcnkiOiJ0YWJsZSIsImNvbmZpZGVuY2UiOjAuODksImJib3hfMmQiOnsiZm9ybWF0IjoieHl4eSIsImNvb3Jkc19ub3JtIjpbMC4wLDAuNjcsMS4wLDEuMF0sImNvb3Jkc19weCI6WzAsMzQ0LDUwNCw1MDRdfX0seyJpZCI6Im9iai1zYXVjZXItMDEiLCJjYXRlZ29yeSI6InNhdWNlciIsImNvbmZpZGVuY2UiOjAuODIsImJib3hfMmQiOnsiZm9ybWF0IjoieHl4eSIsImNvb3Jkc19ub3JtIjpbMC4xNywwLjY5LDAuOCwwLjgxXSwiY29vcmRzX3B4IjpbODgsMzUyLDQwOCw0MTZdfX1dLCJvY3IiOnsiZGV0ZWN0ZWRfbGFuZ3VhZ2VzIjpbImVuIiwiemgtQ04iXSwidGV4dHMiOlt7ImlkIjoidHh0LTAxIiwiY29udGVudCI6Ik1VRyIsImxhbmd1YWdlIjoiZW4iLCJjb25maWRlbmNlIjowLjkxLCJiYm94XzJkIjp7ImZvcm1hdCI6Inh5eHkiLCJjb29yZHNfbm9ybSI6WzAuMywwLjM0LDAuNSwwLjQ1XSwiY29vcmRzX3B4IjpbMTUyLDE3NiwyNTYsMjMyXX0sInRleHRfdHlwZSI6ImxhYmVsIn0seyJpZCI6InR4dC0wMiIsImNvbnRlbnQiOiLmna/lrZAiLCJsYW5ndWFnZSI6InpoLUNOIiwiY29uZmlkZW5jZSI6MC44OCwiYmJveF8yZCI6eyJmb3JtYXQiOiJ4eXh5IiwiY29vcmRzX25vcm0iOlswLjM1LDAuNSwwLjU1LDAuNjFdLCJjb29yZHNfcHgiOlsxNzYsMjU2LDI4MCwzMTJdfSwidGV4dF90eXBlIjoibGFiZWwifV19LCJ2aXN1YWxfc3R5bGUiOnsiZG9taW5hbnRfY29sb3JzIjpbeyJoZXgiOiIjRjJFOEQ1IiwibmFtZSI6Indhcm1fY3JlYW0iLCJwcm9wb3J0aW9uIjowLjM0fSx7ImhleCI6IiNGQUY3RUYiLCJuYW1lIjoiY2VyYW1pY193aGl0ZSIsInByb3BvcnRpb24iOjAuMjZ9LHsiaGV4IjoiI0M4QTk3RSIsIm5hbWUiOiJ3YXJtX2JlaWdlIiwicHJvcG9ydGlvbiI6MC4yNH0seyJoZXgiOiIjOEM2QTRBIiwibmFtZSI6ImJldmVyYWdlX2Jyb3duIiwicHJvcG9ydGlvbiI6MC4xNn1dLCJjb2xvcl9zcGFjZSI6InNSR0IiLCJjYXRlZ29yeSI6ImlsbHVzdHJhdGlvbiIsIm1vb2QiOlsiY296eSIsImNhbG0iXSwibGlnaHRpbmciOiJkYXlsaWdodCIsInRvbmUiOiJ3YXJtIiwiY29uZmlkZW5jZSI6MC44fSwic3BhdGlhbF9yZWxhdGlvbnMiOlt7InN1YmplY3RfaWQiOiJvYmotY3VwLTAxIiwicHJlZGljYXRlIjoib24iLCJvYmplY3RfaWQiOiJvYmotc2F1Y2VyLTAxIiwiY29uZmlkZW5jZSI6MC45Mn0seyJzdWJqZWN0X2lkIjoib2JqLWN1cC0wMSIsInByZWRpY2F0ZSI6ImFib3ZlIiwib2JqZWN0X2lkIjoib2JqLXRhYmxlLTAxIiwiY29uZmlkZW5jZSI6MC45M31dLCJkZXB0aCI6eyJkZXB0aF9vcmRlciI6WyJvYmotY3VwLTAxIiwib2JqLXNhdWNlci0wMSIsIm9iai10YWJsZS0wMSJdLCJtZXRob2QiOiJtb25vY3VsYXJfZXN0aW1hdGlvbiIsImNvbmZpZGVuY2UiOjAuN30sImV4dGVuc2lvbnMiOnsieF9kZW1vX25vdGljZSI6eyJkYXRhX3N0YXR1cyI6IuekuuS+iy/omZrmnoQiLCJub3RlIjoi5pys6K+t5LmJ5bGC5omA5pyJ6K+G5Yir5a2X5q6177yI57G75YirL+WdkOaghy/nva7kv6HluqYvT0NSIOaWh+Wtly/popzoibIv5YWz57O7L+mjjuagvO+8ieWdh+S4uuekuuS+iy/omZrmnoTvvIzku4XmvJTnpLogU0lGIHYxIOagvOW8j+S4juivu+WPlua1geeoi++8jOS4jeS7o+ihqOS7u+S9leecn+WuniBBSSDor4bliKvnu5PmnpzjgIIiLCJ0aW1lX3NvdXJjZSI6InNoZWxsIGRhdGUgLUlzZWNvbmRzIn0sInhfaGRfbm90aWNlIjp7ImRhdGFfc3RhdHVzIjoi56S65L6LL+iZmuaehCIsIm5vdGUiOiLmnKzmlofku7bkuLogZGVtby9zZW1hbnRpYy5qc29uIOeahCA1MTLDlzUxMiDpq5jmuIXmtL7nlJ/npLrkvovvvJvlupXlm74gYmFzZTUxMi5wbmcg5pivIGJhc2UucG5nIOeahCA4IOWAjeacgOi/kemCu+aUvuWkp++8jGNvb3Jkc19ub3JtIOWOn+agt+WkjeeUqOOAgWNvb3Jkc19weCDnsr7noa4gw5c477yb5omA5pyJ6K+G5Yir5a2X5q615LuN5Li656S65L6LL+iZmuaehO+8jOS4jeS7o+ihqOecn+WuniBBSSDor4bliKvnu5PmnpzjgIIiLCJkZXJpdmVkX2Zyb20iOiJkZW1vL3NlbWFudGljLmpzb24ifX19uYi3tQ=="
};

/* ============================================================
   SIF v1 常量（与 src/sif_core.py 一致）
   ============================================================ */
var MAGIC = [0x89,0x53,0x49,0x46,0x0D,0x0A,0x1A,0x0A];
var MAGIC_LEN = 8, LEN_FIELD_LEN = 4, CRC_FIELD_LEN = 4;
var HEADER_OVERHEAD = 12, TRAILER_OVERHEAD = 16;
var SCHEMA_MAJOR = "1";
var REQUIRED_TOP_LEVEL = ["schema_version","provenance","image_ref","caption"];
var VALID_MODEL_TASKS = ["caption","detection","ocr","face","person","segmentation","depth","style","relation","classification"];
var SEMVER_RE = /^\d+\.\d+\.\d+$/;
var SHA256_RE = /^[0-9a-f]{64}$/;
var HEX_COLOR_RE = /^#[0-9A-F]{6}$/;

/* ============================================================
   三类错误态（复刻 sif_core.py 的异常分类与中文措辞）
   ============================================================ */
function SIFError(kind, message){ this.name="SIFError"; this.kind=kind; this.message=message; }
SIFError.prototype = Object.create(Error.prototype);
SIFError.prototype.constructor = SIFError;
function NotSIFError(detail){ return new SIFError("not_sif", "非合法 .sif：" + detail); }
function CorruptSIFError(detail){ return new SIFError("corrupt", "SIF 已损坏：" + detail); }
function SchemaError(detail){ return new SIFError("schema", "语义 schema 不合规：" + detail); }

/* ============================================================
   基础工具
   ============================================================ */
function isPlainObject(v){ return v !== null && typeof v === "object" && !Array.isArray(v); }
function isNum(v){ return typeof v === "number" && isFinite(v); }
function isConf(v){ return isNum(v) && v >= 0 && v <= 1; }
function isNonemptyStr(v){ return typeof v === "string" && v.trim().length > 0; }
function esc(v){
  return String(v === null || v === undefined ? "" : v)
    .replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
    .replace(/"/g,"&quot;").replace(/'/g,"&#39;");
}
function pad8(v){ var s=(v>>>0).toString(16); while(s.length<8){ s="0"+s; } return s; }
function clone(v){ return JSON.parse(JSON.stringify(v)); }
function row(k,v){ return "<tr><th>"+esc(k)+"</th><td>"+v+"</td></tr>"; }
function missing(v){ return (v === undefined || v === null || v === "") ? "（字段缺失）" : v; }
function b64ToBytes(b64){
  var bin = atob(b64);
  var arr = new Uint8Array(bin.length);
  for (var i=0;i<bin.length;i++){ arr[i] = bin.charCodeAt(i) & 0xFF; }
  return arr;
}

/* ============================================================
   CRC32（与 zlib.crc32 同口径：poly 0xEDB88320，初值/终值异或 0xFFFFFFFF）
   ============================================================ */
var CRC_TABLE = null;
function crc32(bytes){
  if (!CRC_TABLE){
    CRC_TABLE = new Uint32Array(256);
    for (var n=0;n<256;n++){
      var c=n;
      for (var k=0;k<8;k++){ c = (c & 1) ? (0xEDB88320 ^ (c>>>1)) : (c>>>1); }
      CRC_TABLE[n] = c>>>0;
    }
  }
  var crc = 0xFFFFFFFF;
  for (var i=0;i<bytes.length;i++){ crc = CRC_TABLE[(crc ^ bytes[i]) & 0xFF] ^ (crc>>>8); }
  return (crc ^ 0xFFFFFFFF)>>>0;
}
function readU32BE(bytes, off){
  return (((bytes[off]<<24) | (bytes[off+1]<<16) | (bytes[off+2]<<8) | bytes[off+3]) >>> 0);
}
function findMagicFromEnd(data){
  for (var i=data.length-MAGIC_LEN;i>=0;i--){
    var ok=true;
    for (var j=0;j<MAGIC_LEN;j++){ if (data[i+j] !== MAGIC[j]){ ok=false; break; } }
    if (ok) return i;
  }
  return -1;
}

/* ============================================================
   schema 校验（复刻 sif_core.validate_semantic，返回错误数组）
   ============================================================ */
function validateBbox(bbox, path, errors){
  if (!isPlainObject(bbox)){ errors.push(path+" 必须是 object"); return; }
  var coords = bbox.coords_norm;
  if (!Array.isArray(coords) || coords.length !== 4 || !coords.every(isNum)){
    errors.push(path+".coords_norm 必须是 4 个数字的数组 [x_min,y_min,x_max,y_max]");
  } else {
    if (coords.some(function(v){ return v<0.0 || v>1.0; })) errors.push(path+".coords_norm 越界（必须 0.0~1.0）");
    if (!(coords[0] <= coords[2] && coords[1] <= coords[3])) errors.push(path+".coords_norm 顺序非法（需 x_min<=x_max 且 y_min<=y_max）");
  }
  if ("format" in bbox && bbox.format !== null && bbox.format !== "xyxy") errors.push(path+".format 必须为 xyxy");
}
function validateProvenance(p, errors){
  if (!isPlainObject(p)){ errors.push("provenance 必须是 object"); return; }
  ["pipeline_name","pipeline_version","recognition_time"].forEach(function(k){
    if (!isNonemptyStr(p[k])) errors.push("provenance."+k+" 必须是非空字符串");
  });
  if (typeof p.recognition_time === "string" && p.recognition_time.indexOf("T") < 0)
    errors.push("provenance.recognition_time 必须是 ISO8601 带时区字符串");
  if (!Array.isArray(p.models) || p.models.length === 0){
    errors.push("provenance.models 必须是非空 array");
  } else {
    p.models.forEach(function(m,i){
      var path = "provenance.models["+i+"]";
      if (!isPlainObject(m)){ errors.push(path+" 必须是 object"); return; }
      ["name","version","task"].forEach(function(k){
        if (!isNonemptyStr(m[k])) errors.push(path+"."+k+" 必须是非空字符串");
      });
      if (typeof m.task === "string" && VALID_MODEL_TASKS.indexOf(m.task) < 0)
        errors.push(path+".task 不是合法枚举值: "+m.task);
      if (!isConf(m.confidence_threshold)) errors.push(path+".confidence_threshold 必须是 0.0~1.0");
    });
  }
  if ("global_confidence_threshold" in p && !isConf(p.global_confidence_threshold))
    errors.push("provenance.global_confidence_threshold 必须是 0.0~1.0");
}
function validateImageRef(ref, errors){
  if (!isPlainObject(ref)){ errors.push("image_ref 必须是 object"); return; }
  ["width","height"].forEach(function(k){
    var v = ref[k];
    if (typeof v !== "number" || typeof v === "boolean" || Math.floor(v) !== v || v <= 0)
      errors.push("image_ref."+k+" 必须是正整数");
  });
  if ("sha256" in ref && ref.sha256 !== null){
    if (typeof ref.sha256 !== "string" || !SHA256_RE.test(ref.sha256))
      errors.push("image_ref.sha256 必须是 64 位小写十六进制");
  }
}
function validateCaption(c, errors){
  if (!isPlainObject(c)){ errors.push("caption 必须是 object"); return; }
  if (!isNonemptyStr(c.short)) errors.push("caption.short 必须是非空字符串");
  if (!isConf(c.confidence)) errors.push("caption.confidence 必须是 0.0~1.0");
  if ("detailed" in c && c.detailed !== null && typeof c.detailed !== "string") errors.push("caption.detailed 必须是字符串");
  if ("tags" in c && c.tags !== null){
    if (!Array.isArray(c.tags) || !c.tags.every(function(t){ return typeof t === "string"; }))
      errors.push("caption.tags 必须是字符串数组");
  }
}
function validateSemantic(s){
  var errors = [];
  if (!isPlainObject(s)) return ["语义层顶层必须是 JSON object"];
  REQUIRED_TOP_LEVEL.forEach(function(k){
    if (!(k in s) || s[k] === null || s[k] === undefined) errors.push("缺少必填顶层字段: "+k);
  });
  if ("schema_version" in s){
    var v = s.schema_version;
    if (typeof v !== "string" || !SEMVER_RE.test(v)) errors.push("schema_version 必须是 MAJOR.MINOR.PATCH 字符串，如 1.0.0");
    else if (v.split(".")[0] !== SCHEMA_MAJOR) errors.push("schema_version 主版本不受支持: "+v);
  }
  if ("provenance" in s) validateProvenance(s.provenance, errors);
  if ("image_ref" in s) validateImageRef(s.image_ref, errors);
  if ("caption" in s) validateCaption(s.caption, errors);
  if ("objects" in s && s.objects !== null){
    if (!Array.isArray(s.objects)) errors.push("objects 必须是 array");
    else s.objects.forEach(function(o,i){
      var path="objects["+i+"]";
      if (!isPlainObject(o)){ errors.push(path+" 必须是 object"); return; }
      if (!isNonemptyStr(o.category)) errors.push(path+".category 必须是非空字符串");
      if (!isConf(o.confidence)) errors.push(path+".confidence 必须是 0.0~1.0");
      validateBbox(o.bbox_2d, path+".bbox_2d", errors);
    });
  }
  if ("ocr" in s && s.ocr !== null){
    if (!isPlainObject(s.ocr)) errors.push("ocr 必须是 object");
    else {
      var texts = s.ocr.texts;
      if (!Array.isArray(texts) || texts.length === 0) errors.push("ocr.texts 必须是非空 array");
      else texts.forEach(function(t,i){
        var path="ocr.texts["+i+"]";
        if (!isPlainObject(t)){ errors.push(path+" 必须是 object"); return; }
        if (!isNonemptyStr(t.content)) errors.push(path+".content 必须是非空字符串");
        if (!isNonemptyStr(t.language)) errors.push(path+".language 必须是 BCP-47 字符串");
        if (!isConf(t.confidence)) errors.push(path+".confidence 必须是 0.0~1.0");
        validateBbox(t.bbox_2d, path+".bbox_2d", errors);
      });
    }
  }
  ["persons","faces"].forEach(function(group){
    var items = s[group];
    if (items === null || items === undefined) return;
    if (!Array.isArray(items)){ errors.push(group+" 必须是 array"); return; }
    items.forEach(function(item,i){
      var path=group+"["+i+"]";
      if (!isPlainObject(item)){ errors.push(path+" 必须是 object"); return; }
      if (!isConf(item.confidence)) errors.push(path+".confidence 必须是 0.0~1.0");
      validateBbox(item.bbox_2d, path+".bbox_2d", errors);
    });
  });
  if ("visual_style" in s && s.visual_style !== null){
    if (!isPlainObject(s.visual_style)) errors.push("visual_style 必须是 object");
    else {
      var colors = s.visual_style.dominant_colors;
      if (colors !== null && colors !== undefined){
        if (!Array.isArray(colors)) errors.push("visual_style.dominant_colors 必须是 array");
        else colors.forEach(function(c,i){
          var path="visual_style.dominant_colors["+i+"]";
          if (!isPlainObject(c)){ errors.push(path+" 必须是 object"); return; }
          if (typeof c.hex !== "string" || !HEX_COLOR_RE.test(c.hex)) errors.push(path+".hex 必须是 #RRGGBB 大写十六进制");
          if (!isConf(c.proportion)) errors.push(path+".proportion 必须是 0.0~1.0");
        });
      }
    }
  }
  return errors;
}

/* ============================================================
   SIF v1 解码（反向找 magic → 长度 → CRC32 → UTF-8 JSON → schema）
   ============================================================ */
function decodeSIF(data){
  var magicAt = findMagicFromEnd(data);
  if (magicAt < 0) throw NotSIFError("未找到 trailer magic（需在文件尾追加 SIF v1 trailer）");
  var trailer = data.subarray(magicAt);
  if (trailer.length < TRAILER_OVERHEAD)
    throw CorruptSIFError("trailer 长度 "+trailer.length+" 小于固定开销 "+TRAILER_OVERHEAD+" 字节");
  var payloadLen = readU32BE(trailer, MAGIC_LEN);
  var expectedLen = TRAILER_OVERHEAD + payloadLen;
  if (trailer.length !== expectedLen)
    throw CorruptSIFError("payload_len="+payloadLen+" 与 trailer 实际长度 "+trailer.length+" 不符（应为 "+expectedLen+"）");
  var payload = trailer.subarray(HEADER_OVERHEAD, HEADER_OVERHEAD+payloadLen);
  var storedCrc = readU32BE(trailer, HEADER_OVERHEAD+payloadLen);
  var computedCrc = crc32(payload);
  if (storedCrc !== computedCrc)
    throw CorruptSIFError("CRC32 不匹配（文件 "+pad8(storedCrc)+" / 计算 "+pad8(computedCrc)+"）");
  var text;
  try { text = new TextDecoder("utf-8",{fatal:true}).decode(payload); }
  catch(e){ throw SchemaError("JSON 解析失败：UTF-8 解码错误（"+e.message+"）"); }
  var semantic;
  try { semantic = JSON.parse(text); }
  catch(e){ throw SchemaError("JSON 解析失败："+e.message); }
  if (!isPlainObject(semantic)) throw SchemaError("语义层顶层必须是 JSON object");
  var errs = validateSemantic(semantic);
  if (errs.length) throw SchemaError(errs.join("；"));
  return { imageBytes: data.subarray(0,magicAt), semantic: semantic };
}

/* ============================================================
   FastRead 本地切片：关键词路由 + 字段映射 + 置信度门控
   （复刻 src/fast_read.py 规则；token 为估算，非真实 tokenizer）
   ============================================================ */
var INTENT_RULES = [
  ["confidence",["置信度","可信度","把握","可靠","确定程度","置信","confidence","confident","reliable","certainty","how sure","可信吗","可靠吗","准吗","有多大把握","有多可靠"]],
  ["provenance",["来源","溯源","管线","模型","生成时间","识别时间","谁生成","元数据","provenance","pipeline","model","generated","generator","metadata","source","who made","谁画的","谁做的","谁创作","谁做的图"]],
  ["spatial",["位置关系","空间关系","相对位置","左右","上方","下方","前后","方位","关系","在哪里","spatial","relation","relative","left of","right of","above","below","where is","上面吗","下面吗","左边吗","右边吗","前面吗","后面吗","碟子上面"]],
  ["ocr",["文字","文本","字样","写了什么","写着","招牌","标语","识别文字","ocr","text","words","read the text","what does it say","写的啥字","写的字","上面写的","写的啥","啥字","写的文字"]],
  ["objects",["物体","对象","目标","有哪些东西","什么东西","检测","物件","物品","object","objects","items","detect","what is in the picture","几个","多少个","有几","多少","数数","有哪些","哪些","列举","列出","元素","东西"]],
  ["describe",["描述","概括","总结","画面","场景","什么","什么样","内容","describe","description","summarize","summary","overview","what is this","tell me about","讲讲","讲一下","说一说","这张图片","讲讲这张"]]
];
var VALID_INTENTS = ["describe","objects","ocr","spatial","provenance","confidence","all"];
function classifyIntent(q){
  try {
    if (typeof q !== "string" || !q.trim()) return "all";
    var lowered = q.toLowerCase();
    for (var i=0;i<INTENT_RULES.length;i++){
      var intent=INTENT_RULES[i][0], kws=INTENT_RULES[i][1];
      for (var j=0;j<kws.length;j++){ if (lowered.indexOf(kws[j].toLowerCase()) >= 0) return intent; }
    }
    return "all";
  } catch(e){ return "all"; }
}
function isCjk(ch){
  var c = ch.charCodeAt(0);
  return (c>=0x3400 && c<=0x4DBF) || (c>=0x4E00 && c<=0x9FFF) || (c>=0xF900 && c<=0xFAFF);
}
function estimateTokens(v){
  var text = typeof v === "string" ? v : JSON.stringify(v);
  var total = 0;
  for (var i=0;i<text.length;i++) total += isCjk(text.charAt(i)) ? 1.5 : 0.3;
  return Math.ceil(total);
}
function confidenceOf(entry){
  if (!isPlainObject(entry)) return null;
  var v = entry.confidence;
  if (typeof v === "boolean" || typeof v !== "number" || !isFinite(v)) return null;
  return v;
}
function fmtConf(v){ return Number(v).toFixed(2); }
function gateFields(fields, minConfidence){
  var dropped = [];
  var caption = fields.caption;
  if (isPlainObject(caption)){
    var cc = confidenceOf(caption);
    if (cc !== null && cc < minConfidence){
      ["detailed","tags"].forEach(function(k){ if (k in caption) delete caption[k]; });
      dropped.push("caption.confidence="+fmtConf(cc));
    }
  }
  var style = fields.visual_style, sc = confidenceOf(style);
  if (sc !== null && sc < minConfidence){
    delete fields.visual_style;
    dropped.push("visual_style.confidence="+fmtConf(sc));
  }
  if (Array.isArray(fields.objects)){
    var kept = [];
    fields.objects.forEach(function(o,i){
      var c = confidenceOf(o);
      if (c !== null && c < minConfidence){
        var category = isPlainObject(o) ? (o.category || "") : "";
        dropped.push("objects["+i+"].confidence="+fmtConf(c)+(category ? "（category="+category+"）" : ""));
      } else kept.push(o);
    });
    fields.objects = kept;
  }
  if (isPlainObject(fields.ocr) && Array.isArray(fields.ocr.texts)){
    var kt = [];
    fields.ocr.texts.forEach(function(t,i){
      var c = confidenceOf(t);
      if (c !== null && c < minConfidence) dropped.push("ocr.texts["+i+"].confidence="+fmtConf(c));
      else kt.push(t);
    });
    fields.ocr.texts = kt;
  }
  if (Array.isArray(fields.spatial_relations)){
    var kr = [];
    fields.spatial_relations.forEach(function(r,i){
      var c = confidenceOf(r);
      if (c !== null && c < minConfidence) dropped.push("spatial_relations["+i+"].confidence="+fmtConf(c));
      else kr.push(r);
    });
    fields.spatial_relations = kr;
  }
  ["persons","faces"].forEach(function(group){
    if (Array.isArray(fields[group])){
      var ki = [];
      fields[group].forEach(function(item,i){
        var c = confidenceOf(item);
        if (c !== null && c < minConfidence) dropped.push(group+"["+i+"].confidence="+fmtConf(c));
        else ki.push(item);
      });
      fields[group] = ki;
    }
  });
  return dropped;
}
function collectAllLowConfidence(s, minConfidence){
  var candidates = [];
  function add(path, entry){ candidates.push([path, confidenceOf(entry)]); }
  if (isPlainObject(s.caption)) add("caption.confidence", s.caption);
  if (Array.isArray(s.objects)) s.objects.forEach(function(o,i){ add("objects["+i+"].confidence", o); });
  if (isPlainObject(s.ocr) && Array.isArray(s.ocr.texts)) s.ocr.texts.forEach(function(t,i){ add("ocr.texts["+i+"].confidence", t); });
  add("visual_style.confidence", s.visual_style);
  if (Array.isArray(s.spatial_relations)) s.spatial_relations.forEach(function(r,i){ add("spatial_relations["+i+"].confidence", r); });
  add("depth.confidence", s.depth);
  ["persons","faces"].forEach(function(group){
    if (Array.isArray(s[group])) s[group].forEach(function(item,i){ add(group+"["+i+"].confidence", item); });
  });
  return candidates.filter(function(x){ return x[1] !== null && x[1] < minConfidence; })
                   .map(function(x){ return x[0]+"="+fmtConf(x[1]); });
}
function confidenceSummary(s, minConfidence){
  var rows = [];
  function add(path, entry, extra){
    var v = confidenceOf(entry);
    if (v !== null){
      var r = { path: path, confidence: v };
      if (extra) Object.keys(extra).forEach(function(k){ r[k] = extra[k]; });
      r.below_threshold = v < minConfidence;
      rows.push(r);
    }
  }
  if (isPlainObject(s.caption)) add("caption.confidence", s.caption);
  if (Array.isArray(s.objects)) s.objects.forEach(function(o,i){
    add("objects["+i+"].confidence", o, { category: isPlainObject(o) ? o.category : null });
  });
  if (isPlainObject(s.ocr) && Array.isArray(s.ocr.texts)) s.ocr.texts.forEach(function(t,i){
    add("ocr.texts["+i+"].confidence", t, { content: isPlainObject(t) ? t.content : null });
  });
  add("visual_style.confidence", s.visual_style);
  if (Array.isArray(s.spatial_relations)) s.spatial_relations.forEach(function(r,i){ add("spatial_relations["+i+"].confidence", r); });
  add("depth.confidence", s.depth);
  return rows;
}
function extractFields(s, intent){
  var fields = {};
  function pick(obj, keys){
    var out = {};
    keys.forEach(function(k){ if (k in obj) out[k] = obj[k]; });
    return out;
  }
  if (intent === "describe"){
    if (isPlainObject(s.caption)) fields.caption = pick(s.caption, ["short","detailed","tags","confidence"]);
    if (isPlainObject(s.visual_style)) fields.visual_style = clone(s.visual_style);
  } else if (intent === "objects"){
    if (Array.isArray(s.objects)) fields.objects = s.objects.filter(isPlainObject).map(function(o){
      return pick(o, ["category","confidence","bbox_2d","attributes"]);
    });
  } else if (intent === "ocr"){
    if (isPlainObject(s.ocr) && Array.isArray(s.ocr.texts)) fields.ocr = { texts: clone(s.ocr.texts) };
  } else if (intent === "spatial"){
    if (Array.isArray(s.spatial_relations)) fields.spatial_relations = clone(s.spatial_relations);
    if (Array.isArray(s.objects)) fields.objects = s.objects.filter(isPlainObject).map(function(o){
      return pick(o, ["id","category","bbox_2d"]);
    });
  } else if (intent === "provenance"){
    if (isPlainObject(s.provenance)) fields.provenance = clone(s.provenance);
    if (isPlainObject(s.extensions) && "x_ai_encoding" in s.extensions) fields.x_ai_encoding = clone(s.extensions.x_ai_encoding);
  } else if (intent === "confidence"){
    fields.confidence_summary = [];
  } else if (intent === "all"){
    fields = clone(s);
  }
  return fields;
}
function sliceSemantic(s, intent, minConfidence){
  var normalized = VALID_INTENTS.indexOf(intent) >= 0 ? intent : "all";
  if (!isPlainObject(s)) s = {};
  var mc = isNum(minConfidence) ? minConfidence : 0.7;
  var dataStatus = "未声明";
  if (isPlainObject(s.extensions) && isPlainObject(s.extensions.x_demo_notice) && s.extensions.x_demo_notice.data_status != null)
    dataStatus = s.extensions.x_demo_notice.data_status;
  var fields = extractFields(s, normalized);
  var fallback = [];
  if (normalized === "confidence"){
    fields.confidence_summary = confidenceSummary(s, mc);
    fallback = fallback.concat(collectAllLowConfidence(s, mc));
  } else {
    fallback = fallback.concat(gateFields(fields, mc));
  }
  return {
    intent: normalized,
    data_status: dataStatus,
    fields: fields,
    needs_pixel_fallback: fallback,
    token_estimate: estimateTokens(fields),
    truncated_by_budget: false
  };
}

/* ============================================================
   渲染辅助
   ============================================================ */
function confBar(v){
  if (!isNum(v)) return '<span class="muted">—</span>';
  var pct = Math.round(v*100);
  var color = v >= 0.7 ? "#3fb950" : (v >= 0.5 ? "#e3b341" : "#f85149");
  return '<span class="conf"><span class="conf-track"><span class="conf-fill" style="width:'+pct+'%;background:'+color+'"></span></span><span class="conf-num">'+v.toFixed(2)+'</span></span>';
}
function fmtVal(v){
  if (v === null) return '<span class="muted">null</span>';
  if (v === undefined) return '<span class="muted">undefined</span>';
  if (Array.isArray(v)){
    if (v.length === 0) return '<span class="muted">[]</span>';
    return '<div class="arr">'+v.map(function(x){ return '<div class="arr-item">'+fmtVal(x)+'</div>'; }).join("")+'</div>';
  }
  if (isPlainObject(v)){
    var keys = Object.keys(v);
    if (keys.length === 0) return '<span class="muted">{}</span>';
    return '<table class="kv">'+keys.map(function(k){ return row(k, fmtVal(v[k])); }).join("")+'</table>';
  }
  if (typeof v === "number") return '<span class="num">'+esc(v)+'</span>';
  if (typeof v === "boolean") return '<span class="bool">'+v+'</span>';
  return '<span>'+esc(v)+'</span>';
}
function bboxSource(b){
  if (!isPlainObject(b)) return '<span class="muted">无</span>';
  if (Array.isArray(b.coords_norm) && b.coords_norm.length === 4 && b.coords_norm.every(isNum)) return '<span class="src-norm">coords_norm</span>';
  if (Array.isArray(b.coords_px) && b.coords_px.length === 4 && b.coords_px.every(isNum)) return '<span class="src-px">coords_px</span>';
  return '<span class="muted">无有效坐标</span>';
}
function renderCaption(c){
  if (!isPlainObject(c)) return '<div class="empty">未携带 caption 字段</div>';
  var tags = Array.isArray(c.tags) ? c.tags.map(function(t){ return '<span class="tag">'+esc(t)+'</span>'; }).join(" ") : "";
  return '<table class="kv">' +
    row("short", esc(c.short)) +
    row("detailed", esc(c.detailed)) +
    row("tags", tags || '<span class="muted">—</span>') +
    row("confidence", confBar(c.confidence)) + '</table>';
}
function renderProvenance(p){
  if (!isPlainObject(p)) return '<div class="empty">未携带 provenance 字段</div>';
  var models = Array.isArray(p.models) ? '<table class="list"><thead><tr><th>name</th><th>version</th><th>task</th><th>threshold</th></tr></thead><tbody>'+
    p.models.map(function(m){
      if (!isPlainObject(m)) return "";
      return '<tr><td>'+esc(m.name)+'</td><td>'+esc(m.version)+'</td><td><span class="pred">'+esc(m.task)+'</span></td><td>'+esc(m.confidence_threshold)+'</td></tr>';
    }).join("")+'</tbody></table>' : '<span class="muted">—</span>';
  return '<table class="kv">' +
    row("pipeline_name", esc(p.pipeline_name)) +
    row("pipeline_version", esc(p.pipeline_version)) +
    row("recognition_time", '<span class="mono">'+esc(p.recognition_time)+'</span>') +
    row("global_confidence_threshold", esc(p.global_confidence_threshold)) +
    row("models", models) + '</table>';
}
function renderObjectList(objects){
  if (!Array.isArray(objects) || objects.length === 0) return '<div class="empty">未携带 objects</div>';
  return '<table class="list"><thead><tr><th>#</th><th>类别</th><th>置信度</th><th>bbox 来源</th><th>属性</th></tr></thead><tbody>'+
    objects.map(function(o,i){
      if (!isPlainObject(o)) return '<tr><td>'+i+'</td><td colspan="4" class="muted">非法条目</td></tr>';
      return '<tr><td>'+i+'</td><td><span class="cat">'+esc(o.category || "—")+'</span></td><td>'+confBar(o.confidence)+'</td><td>'+bboxSource(o.bbox_2d)+'</td><td>'+esc(Array.isArray(o.attributes) ? o.attributes.join(", ") : "—")+'</td></tr>';
    }).join("")+'</tbody></table>';
}
function renderOcrList(ocr){
  if (!isPlainObject(ocr) || !Array.isArray(ocr.texts) || ocr.texts.length === 0) return '<div class="empty">未携带 ocr.texts</div>';
  var langs = Array.isArray(ocr.detected_languages) ? '<span class="muted">检测语言：'+esc(ocr.detected_languages.join(", "))+'</span>' : '';
  return langs+'<table class="list"><thead><tr><th>#</th><th>文字</th><th>语言</th><th>置信度</th><th>bbox 来源</th></tr></thead><tbody>'+
    ocr.texts.map(function(t,i){
      if (!isPlainObject(t)) return '<tr><td>'+i+'</td><td colspan="4" class="muted">非法条目</td></tr>';
      return '<tr><td>'+i+'</td><td><span class="text-content">'+esc(t.content || "—")+'</span></td><td>'+esc(t.language || "—")+'</td><td>'+confBar(t.confidence)+'</td><td>'+bboxSource(t.bbox_2d)+'</td></tr>';
    }).join("")+'</tbody></table>';
}
function renderVisualStyle(vs){
  if (!isPlainObject(vs)) return '<div class="empty">未携带 visual_style</div>';
  var colors = Array.isArray(vs.dominant_colors) ? vs.dominant_colors.map(function(c){
    if (!isPlainObject(c)) return "";
    var hex = typeof c.hex === "string" ? c.hex : "#000000";
    return '<div class="color-chip"><span class="swatch" style="background:'+esc(hex)+'"></span><span>'+esc(hex)+'</span><span class="muted">'+esc(c.name || "")+'</span><span class="num">'+(isNum(c.proportion) ? c.proportion.toFixed(2) : "—")+'</span></div>';
  }).join("") : "";
  return '<table class="kv">' +
    row("dominant_colors", colors || '<span class="muted">—</span>') +
    row("color_space", esc(vs.color_space)) +
    row("category", esc(vs.category)) +
    row("mood", esc(Array.isArray(vs.mood) ? vs.mood.join(", ") : vs.mood)) +
    row("lighting", esc(vs.lighting)) +
    row("tone", esc(vs.tone)) +
    row("confidence", confBar(vs.confidence)) + '</table>';
}
function renderRelations(rels){
  if (!Array.isArray(rels) || rels.length === 0) return '<div class="empty">未携带 spatial_relations</div>';
  return '<table class="list"><thead><tr><th>主体</th><th>关系</th><th>客体</th><th>置信度</th></tr></thead><tbody>'+
    rels.map(function(r){
      if (!isPlainObject(r)) return "";
      return '<tr><td>'+esc(r.subject_id)+'</td><td><span class="pred">'+esc(r.predicate)+'</span></td><td>'+esc(r.object_id)+'</td><td>'+confBar(r.confidence)+'</td></tr>';
    }).join("")+'</tbody></table>';
}
function renderExtensions(ext){
  if (!isPlainObject(ext) || Object.keys(ext).length === 0) return '<div class="empty">未携带 extensions</div>';
  return Object.keys(ext).map(function(k){
    var isAI = (k === "x_ai_encoding");
    return '<div class="ext-block"><div class="ext-key">'+esc(k)+(isAI ? ' <span class="badge">详见 AI 意图区</span>' : '')+'</div>'+fmtVal(ext[k])+'</div>';
  }).join("");
}
function renderAI(s){
  var ext = isPlainObject(s.extensions) ? s.extensions : {};
  var block = ext.x_ai_encoding;
  if (!isPlainObject(block))
    return '<div class="degrade">该图未携带 <code>extensions.x_ai_encoding</code> 块（或块不是 object）。已软降级：不展示、不伪造生成参数字段，不抛错。</div>';
  var notes = [];
  var version = block.version;
  if (typeof version !== "string" || !SEMVER_RE.test(version)) notes.push("块版本字段缺失或非法（"+esc(String(version))+"），已按共有字段兼容读取");
  else if (version.split(".")[0] !== "1") notes.push("块版本 "+esc(version)+" 与解码器 1.0.0 主版本不同，按共有字段兼容读取");
  if (block.intent_type !== "generation_intent") notes.push("intent_type 不是 generation_intent，按未知意图处理，不猜测生成参数");
  var gi = block.generation_intent;
  if (!isPlainObject(gi)){ notes.push("缺少 generation_intent（生成意图不完整），跳过生成参数展示，不回退到猜测默认值"); gi = null; }
  var dp = block.decode_profile;
  if (!isPlainObject(dp)){ notes.push("缺少 decode_profile（无内置解码指令），已退化为直接输出核心 caption + ocr + objects；未调用任何外部服务"); dp = null; }
  var html = "";
  var isExample = block.data_status === "example" || (isPlainObject(ext.x_demo_notice) && /示例/.test(String(ext.x_demo_notice.data_status || "")));
  if (isExample){
    html += '<div class="example-banner"><strong>【数据声明】示例/虚构</strong><div>该块 data_status = "example"。所有生成参数与解码期望均为结构演示值，不代表任何真实 AI 生成记录，未调用任何外部服务。</div>'+
      (typeof block.example_notice === "string" && block.example_notice ? '<div class="muted">'+esc(block.example_notice)+'</div>' : '')+'</div>';
  }
  if (notes.length) html += '<div class="degrade"><strong>【降级说明】该块的 AI 意图编码存在以下问题，已软降级：</strong><ul>'+notes.map(function(n){ return '<li>'+n+'</li>'; }).join("")+'</ul></div>';
  html += '<h4>一、原始生成意图（编码侧写入，原样还原）</h4>';
  if (!gi) html += '<div class="empty">（无可用 generation_intent，不展示、不猜测）</div>';
  else {
    var model = isPlainObject(gi.model) ? (esc(gi.model.name || "—")+" / "+esc(gi.model.version || "—")) : "—";
    html += '<table class="kv">' +
      row("prompt", esc(missing(gi.prompt))) +
      row("negative_prompt", esc(missing(gi.negative_prompt))) +
      row("seed", esc(missing(gi.seed))) +
      row("model", model) +
      row("sampler", esc(missing(gi.sampler))) +
      row("steps", esc(missing(gi.steps))) +
      row("cfg_scale", esc(missing(gi.cfg_scale))) +
      row("generation_time", esc(missing(gi.generation_time))) + '</table>';
  }
  html += '<h4>二、解码期望（decode_profile，纯文本读取，不调用 API）</h4>';
  if (!dp) html += '<div class="empty">（无内置 decode_profile，见上文降级说明）</div>';
  else {
    var oe = isPlainObject(dp.output_expectation) ? dp.output_expectation : {};
    html += '<table class="kv">' +
      row("decode_instruction", esc(missing(dp.decode_instruction))) +
      row("target_model_prompt", esc(missing(dp.target_model_prompt))) +
      row("output_expectation.description", esc(missing(oe.description))) +
      row("output_expectation.format", esc(missing(oe.format))) +
      row("output_expectation.language", esc(missing(oe.language))) +
      row("output_expectation.max_length", esc(missing(oe.max_length))) + '</table>';
  }
  return html;
}
function renderFastResult(sliced){
  var status = sliced.data_status || "未声明";
  var decl = status === "未声明"
    ? "【数据声明】该语义层未声明数据来源状态（数据不足），不得视为真实识别结果。"
    : "【数据声明】本语义层识别结果为「"+esc(status)+"」，仅用于演示格式与读取流程，不代表任何真实 AI 识别结果。";
  var html = '<div class="fast-decl">'+decl+'</div>';
  html += '<div class="fast-meta">'+
    '<span class="badge">判定意图 '+esc(sliced.intent)+'</span>'+
    '<span class="badge badge-warn">查看器内本地切片 · token 非真实计数（CJK 1.5 / 其他 0.3 估算）</span>'+
    '<span class="badge">估算 token ≈ '+sliced.token_estimate+'</span>'+
    '<span class="badge">未调用任何 API</span></div>';
  html += '<h4>【字段切片】</h4><pre class="slice-json">'+esc(JSON.stringify(sliced.fields, null, 2))+'</pre>';
  var confFb = sliced.needs_pixel_fallback.filter(function(x){ return x.indexOf("（token预算裁剪）") < 0; });
  var budgetFb = sliced.needs_pixel_fallback.filter(function(x){ return x.indexOf("（token预算裁剪）") >= 0; });
  if (confFb.length) html += '<div class="fallback"><strong>以下字段置信度不足，若问题依赖它们请回看像素：</strong><ul>'+confFb.map(function(x){ return '<li>'+esc(x)+'</li>'; }).join("")+'</ul></div>';
  if (budgetFb.length) html += '<div class="fallback"><strong>以下字段因 token 预算被裁剪（估算）：</strong><ul>'+budgetFb.map(function(x){ return '<li>'+esc(x)+'</li>'; }).join("")+'</ul></div>';
  return html;
}

/* ============================================================
   页面交互
   ============================================================ */
var currentSemantic = null;
var currentImageUrl = null;

function $(id){ return document.getElementById(id); }
function setStatus(text, cls){ var el=$("status"); el.textContent=text; el.className="status"+(cls ? " "+cls : ""); }
function showNotice(text){
  var el=$("notice"); el.textContent=text; el.classList.add("show");
  clearTimeout(showNotice._t); showNotice._t=setTimeout(function(){ el.classList.remove("show"); },1800);
}
var ERROR_TITLES = { not_sif:"非合法 .sif", corrupt:"SIF 已损坏", schema:"语义 schema 不合规" };
function showError(kind, message, meta){
  var box=$("errorBox");
  box.className="error-box kind-"+kind;
  $("errorTitle").textContent=ERROR_TITLES[kind] || "解析错误";
  $("errorMsg").textContent=message;
  $("errorMeta").textContent=meta || "";
  box.style.display="block";
}
function hideError(){ $("errorBox").style.display="none"; }
function detectMime(b){
  if (b.length>=8 && b[0]===0x89 && b[1]===0x50 && b[2]===0x4E && b[3]===0x47 && b[4]===0x0D && b[5]===0x0A && b[6]===0x1A && b[7]===0x0A) return "image/png";
  if (b.length>=3 && b[0]===0xFF && b[1]===0xD8 && b[2]===0xFF) return "image/jpeg";
  return "application/octet-stream";
}
function renderBboxes(s, imgW, imgH){
  var layer = $("bboxLayer");
  layer.innerHTML = "";
  var count = 0;
  function addBox(bbox, label, cls){
    var b = isPlainObject(bbox) ? bbox : {};
    var pct = null;
    if (Array.isArray(b.coords_norm) && b.coords_norm.length === 4 && b.coords_norm.every(isNum)){
      var c = b.coords_norm;
      pct = { l:c[0]*100, t:c[1]*100, w:(c[2]-c[0])*100, h:(c[3]-c[1])*100, src:"coords_norm" };
    } else if (Array.isArray(b.coords_px) && b.coords_px.length === 4 && b.coords_px.every(isNum) && imgW && imgH){
      var p = b.coords_px;
      pct = { l:p[0]/imgW*100, t:p[1]/imgH*100, w:(p[2]-p[0])/imgW*100, h:(p[3]-p[1])/imgH*100, src:"coords_px" };
    }
    if (!pct) return;
    var div = document.createElement("div");
    div.className = "bbox "+cls;
    div.style.left = pct.l+"%"; div.style.top = pct.t+"%";
    div.style.width = pct.w+"%"; div.style.height = pct.h+"%";
    div.title = label+" · "+pct.src;
    var lab = document.createElement("span");
    lab.className = "bbox-label"; lab.textContent = label;
    div.appendChild(lab); layer.appendChild(div); count++;
  }
  if (Array.isArray(s.objects)) s.objects.forEach(function(o){
    if (!isPlainObject(o)) return;
    addBox(o.bbox_2d, (o.category || "?")+" "+(isNum(o.confidence) ? o.confidence.toFixed(2) : ""), "obj");
  });
  if (isPlainObject(s.ocr) && Array.isArray(s.ocr.texts)) s.ocr.texts.forEach(function(t){
    if (!isPlainObject(t)) return;
    addBox(t.bbox_2d, (t.content || "?")+" "+(isNum(t.confidence) ? t.confidence.toFixed(2) : ""), "ocr");
  });
  $("bboxCount").textContent = count+" 个框";
  layer.style.display = $("bboxToggle").checked ? "block" : "none";
}
function renderAll(result){
  var s = result.semantic;
  var mime = detectMime(result.imageBytes);
  if (currentImageUrl) URL.revokeObjectURL(currentImageUrl);
  currentImageUrl = URL.createObjectURL(new Blob([result.imageBytes], { type:mime }));
  var img = $("previewImg");
  img.onload = function(){ renderBboxes(s, img.naturalWidth, img.naturalHeight); };
  img.onerror = function(){ renderBboxes(s, (s.image_ref && s.image_ref.width) || 0, (s.image_ref && s.image_ref.height) || 0); };
  img.src = currentImageUrl;
  $("imgMeta").textContent = "mime "+mime+" · "+result.imageBytes.length+" 字节 · 声明 "+(s.image_ref ? s.image_ref.width+"×"+s.image_ref.height : "未声明");
  $("secObjects").innerHTML = renderObjectList(s.objects);
  $("secOcr").innerHTML = renderOcrList(s.ocr);
  $("secCaption").innerHTML = renderCaption(s.caption);
  $("secProvenance").innerHTML = renderProvenance(s.provenance);
  $("secImageRef").innerHTML = isPlainObject(s.image_ref) ? fmtVal(s.image_ref) : '<div class="empty">未携带 image_ref</div>';
  $("secVisualStyle").innerHTML = renderVisualStyle(s.visual_style);
  $("secRelations").innerHTML = renderRelations(s.spatial_relations);
  $("secDepth").innerHTML = (s.depth !== null && s.depth !== undefined) ? fmtVal(s.depth) : '<div class="empty">未携带 depth</div>';
  $("secExtensions").innerHTML = renderExtensions(s.extensions);
  $("secAI").innerHTML = renderAI(s);
  $("rawJson").textContent = JSON.stringify(s, null, 2);
  $("fastResult").innerHTML = "";
  $("results").style.display = "block";
}
function handleBytes(bytes, name){
  hideError();
  try {
    var result = decodeSIF(bytes);
    currentSemantic = result.semantic;
    setStatus(name+" · "+bytes.length+" 字节 · 解析成功（magic@尾部 / CRC32 OK / schema OK）", "ok");
    renderAll(result);
  } catch(err){
    currentSemantic = null;
    $("results").style.display = "none";
    showError(err.kind || "schema", err.message, name+" · "+bytes.length+" 字节");
    setStatus(name+" · 解析失败");
  }
}
function loadFile(file){
  var reader = new FileReader();
  reader.onload = function(e){ handleBytes(new Uint8Array(e.target.result), file.name); };
  reader.onerror = function(){ showError("not_sif", "非合法 .sif：文件读取失败（"+file.name+"）"); };
  reader.readAsArrayBuffer(file);
}
function loadDemo(key){
  try {
    var bytes = b64ToBytes(DEMOS[key]);
    var label = key === "sample_hd" ? "demo/sample_hd.sif（512×512 高清/示例虚构）" : (key === "sample" ? "demo/sample.sif" : "demo/sample_ai.sif")+"（内置示例/虚构）";
    handleBytes(bytes, label);
  } catch(e){ showError("not_sif", "非合法 .sif：内置示例解码失败（"+e.message+"）"); }
}
function runQuestion(q){
  if (!currentSemantic){ showNotice("请先加载一个 .sif 文件"); return; }
  var intent = classifyIntent(q);
  var sliced = sliceSemantic(currentSemantic, intent, 0.7);
  $("fastQuestion").value = q;
  $("fastResult").innerHTML = renderFastResult(sliced);
}
function copyRaw(){
  var text = $("rawJson").textContent || "";
  function fallbackCopy(){
    var ta = document.createElement("textarea");
    ta.value = text; ta.style.position="fixed"; ta.style.opacity="0";
    document.body.appendChild(ta); ta.select();
    try { document.execCommand("copy"); showNotice("已复制原始 JSON"); }
    catch(e){ showNotice("复制失败，请手动选择文本"); }
    document.body.removeChild(ta);
  }
  if (navigator.clipboard && navigator.clipboard.writeText)
    navigator.clipboard.writeText(text).then(function(){ showNotice("已复制原始 JSON"); }, fallbackCopy);
  else fallbackCopy();
}
/* ==== T2-PANEL BEGIN ==== */
function loadBase64Text(){
  var raw = ($("b64Input").value || "").replace(/\s+/g, "");
  if (!raw){ showError("not_sif", "非合法 .sif：Base64 输入为空"); return; }
  var bytes;
  try { bytes = b64ToBytes(raw); }
  catch(e){ showError("not_sif", "非合法 .sif：Base64 解码失败（"+e.message+"）"); return; }
  handleBytes(bytes, "Base64 粘贴 · "+bytes.length+" 字节");
}
/* ==== T2-PANEL END ==== */
function init(){
  $("fileInput").addEventListener("change", function(e){ if (e.target.files && e.target.files[0]) loadFile(e.target.files[0]); });
  var dz = $("dropZone");
  dz.addEventListener("dragover", function(e){ e.preventDefault(); dz.classList.add("drag-over"); });
  dz.addEventListener("dragleave", function(){ dz.classList.remove("drag-over"); });
  dz.addEventListener("drop", function(e){
    e.preventDefault(); dz.classList.remove("drag-over");
    if (e.dataTransfer.files && e.dataTransfer.files[0]) loadFile(e.dataTransfer.files[0]);
  });
  $("demoBtn").addEventListener("click", function(){ loadDemo("sample"); });
  $("demoAiBtn").addEventListener("click", function(){ loadDemo("sample_ai"); });
  $("demoHdBtn").addEventListener("click", function(){ loadDemo("sample_hd"); });
  // ==== T2-PANEL BEGIN ====
  $("b64LoadBtn").addEventListener("click", loadBase64Text);
  $("b64DemoBtn").addEventListener("click", function(){ $("b64Input").value = DEMOS.sample_ai; loadBase64Text(); });
  // ==== T2-PANEL END ====
  $("bboxToggle").addEventListener("change", function(){
    $("bboxLayer").style.display = this.checked ? "block" : "none";
  });
  $("askBtn").addEventListener("click", function(){ runQuestion($("fastQuestion").value); });
  $("fastQuestion").addEventListener("keydown", function(e){ if (e.key === "Enter") runQuestion(this.value); });
  $("copyBtn").addEventListener("click", copyRaw);
  var quick = [
    ["describe","描述这张图片"],["objects","有哪些物体"],["ocr","写了什么文字"],
    ["spatial","位置关系"],["provenance","图片来源与模型"],["confidence","置信度如何"],["all","全部字段"]
  ];
  $("quickRow").innerHTML = quick.map(function(x){
    return '<button class="btn ghost sm" data-q="'+esc(x[1])+'" title="意图：'+x[0]+'">'+x[0]+' · '+esc(x[1])+'</button>';
  }).join("");
  Array.prototype.forEach.call($("quickRow").querySelectorAll("button"), function(btn){
    btn.addEventListener("click", function(){ runQuestion(btn.getAttribute("data-q")); });
  });
}
if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", init);
