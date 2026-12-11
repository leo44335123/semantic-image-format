
"use strict";

/* ============================================================
   内置示例（示例/虚构）：base64 编码的 demo/sample.sif 与 demo/sample_ai.sif
   占位符在实现阶段由磁盘文件注入；此处仅作字符串常量，绝无网络请求。
   ============================================================ */
var DEMOS = {
  sample: "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAABOElEQVR42u3YPQrCQBAF4JzPo3gIT+BFbDyFhbYBIRaCWIiIEhAhYGUgEJbExP2ZmZ2ND15jis37yGxWkj2v+6STAQCAKsD5mI/8/HpFNaBzhbw9ywiNNE4AgBHCCGGEMEI4iX3yuBSuiQ8Yaracz4bCgfEBvKvSpq5N2nUO+UYOQNW+YxAdIfInIL0HzCkK3wPe8xMEMOPxFqpLm4kMcE2nPQAAhAOq171N8gAnhl6AJQMA6k3savD/N0oI6C8+KcC4QSnA/iEAAMA090BibyGzZZLnwNAxzHgSA/AbwP5hiw8g92mRBBDz26gKwHa18A4JIKRAnX8FlLdTHRJAs5QEoLmTGUKAGXpA/x4CIQMUu3WskD0Bte3d9oC26kFvobilyc4BGyfr+uwAgQAAAAAAAAAAADHzAa10ftIED6IhAAAAAElFTkSuQmCCiVNJRg0KGgoAAAwpeyJzY2hlbWFfdmVyc2lvbiI6IjEuMC4wIiwic2VtYW50aWNfaWQiOiJhMWIyYzNkNC0wMDAwLTQwMDAtODAwMC0wMDAwMDAwMDAwMDIiLCJwcm92ZW5hbmNlIjp7InBpcGVsaW5lX25hbWUiOiJb56S65L6LL+iZmuaehF0gc2lmLWRlbW8tcGlwZWxpbmUiLCJwaXBlbGluZV92ZXJzaW9uIjoiMS4wLjAiLCJyZWNvZ25pdGlvbl90aW1lIjoiMjAyNi0xMi0xMFQwNTowNTo1MiswODowMCIsImdsb2JhbF9jb25maWRlbmNlX3RocmVzaG9sZCI6MC41LCJtb2RlbHMiOlt7Im5hbWUiOiJb56S65L6LL+iZmuaehF0gZGVtby1jYXB0aW9uLW1vZGVsIiwidmVyc2lvbiI6ImV4YW1wbGUtb25seSIsInRhc2siOiJjYXB0aW9uIiwiY29uZmlkZW5jZV90aHJlc2hvbGQiOjAuNX0seyJuYW1lIjoiW+ekuuS+iy/omZrmnoRdIGRlbW8tZGV0ZWN0aW9uLW1vZGVsIiwidmVyc2lvbiI6ImV4YW1wbGUtb25seSIsInRhc2siOiJkZXRlY3Rpb24iLCJjb25maWRlbmNlX3RocmVzaG9sZCI6MC41fSx7Im5hbWUiOiJb56S65L6LL+iZmuaehF0gZGVtby1vY3ItbW9kZWwiLCJ2ZXJzaW9uIjoiZXhhbXBsZS1vbmx5IiwidGFzayI6Im9jciIsImNvbmZpZGVuY2VfdGhyZXNob2xkIjowLjZ9XX0sImltYWdlX3JlZiI6eyJ3aWR0aCI6NjQsImhlaWdodCI6NjQsImZvcm1hdCI6InBuZyIsInNoYTI1NiI6IjYyMmNiZDhkZTFkYzUyM2YxMjg1MjA2ZTYxNmY5Njk0ODI0ZmQzYmVlYTU3MGE3NzdjOGMxMWM5ZWJmYzcwOGUiLCJ1cmkiOiJkZW1vL2Jhc2UucG5nIn0sImNhcHRpb24iOnsic2hvcnQiOiLkuIDlj6rnmb3oibLpmbbnk7fmna/mlL7lnKjmnKjmoYzkuIrvvIzmna/nop/nm7jooazvvIzmna/lj6PljYfotbfng63msJQiLCJkZXRhaWxlZCI6IlvnpLrkvosv6Jma5p6EXSDlrqTlhoXmoYzpnaLlnLrmma/vvJrkuIDlj6rnmb3oibLpmbbnk7fmna/lsYXkuK3mlL7lnKjmtYXmnKjoibLmoYzpnaLkuIrvvIzkuIvmlrnmnInkuIDlj6rmtYXoibLmna/nop/vvIzlj7PkvqfmmK/njq/lvaLmna/miorvvIzmna/lj6Plj6/op4Hppa7lk4HmtrLpnaLvvIzkuIrmlrnkuInnvJXng63msJTjgILmnKzlm77nlLHmoIflh4blupPku6PnoIHnu5jliLbvvIzkuI3lrZjlnKjnnJ/lrp7mi43mkYTlr7nosaHjgIIiLCJ0YWdzIjpbImluZG9vciIsImN1cCIsInRhYmxlIiwic2F1Y2VyIiwic3RlYW0iXSwiY29uZmlkZW5jZSI6MC45M30sIm9iamVjdHMiOlt7ImlkIjoib2JqLWN1cC0wMSIsImNhdGVnb3J5IjoiY3VwIiwiY29uZmlkZW5jZSI6MC45NSwiYmJveF8yZCI6eyJmb3JtYXQiOiJ4eXh5IiwiY29vcmRzX25vcm0iOlswLjEsMC4xMSwwLjg1LDAuNzNdLCJjb29yZHNfcHgiOls2LDcsNTUsNDddfSwiYXR0cmlidXRlcyI6WyJjZXJhbWljIiwid2hpdGUiLCJ3aXRoX2hhbmRsZSJdfSx7ImlkIjoib2JqLXRhYmxlLTAxIiwiY2F0ZWdvcnkiOiJ0YWJsZSIsImNvbmZpZGVuY2UiOjAuODksImJib3hfMmQiOnsiZm9ybWF0IjoieHl4eSIsImNvb3Jkc19ub3JtIjpbMC4wLDAuNjcsMS4wLDEuMF0sImNvb3Jkc19weCI6WzAsNDMsNjMsNjNdfX0seyJpZCI6Im9iai1zYXVjZXItMDEiLCJjYXRlZ29yeSI6InNhdWNlciIsImNvbmZpZGVuY2UiOjAuODIsImJib3hfMmQiOnsiZm9ybWF0IjoieHl4eSIsImNvb3Jkc19ub3JtIjpbMC4xNywwLjY5LDAuOCwwLjgxXSwiY29vcmRzX3B4IjpbMTEsNDQsNTEsNTJdfX1dLCJvY3IiOnsiZGV0ZWN0ZWRfbGFuZ3VhZ2VzIjpbImVuIiwiemgtQ04iXSwidGV4dHMiOlt7ImlkIjoidHh0LTAxIiwiY29udGVudCI6Ik1VRyIsImxhbmd1YWdlIjoiZW4iLCJjb25maWRlbmNlIjowLjkxLCJiYm94XzJkIjp7ImZvcm1hdCI6Inh5eHkiLCJjb29yZHNfbm9ybSI6WzAuMywwLjM0LDAuNSwwLjQ1XSwiY29vcmRzX3B4IjpbMTksMjIsMzIsMjldfSwidGV4dF90eXBlIjoibGFiZWwifSx7ImlkIjoidHh0LTAyIiwiY29udGVudCI6Iuadr+WtkCIsImxhbmd1YWdlIjoiemgtQ04iLCJjb25maWRlbmNlIjowLjg4LCJiYm94XzJkIjp7ImZvcm1hdCI6Inh5eHkiLCJjb29yZHNfbm9ybSI6WzAuMzUsMC41LDAuNTUsMC42MV0sImNvb3Jkc19weCI6WzIyLDMyLDM1LDM5XX0sInRleHRfdHlwZSI6ImxhYmVsIn1dfSwidmlzdWFsX3N0eWxlIjp7ImRvbWluYW50X2NvbG9ycyI6W3siaGV4IjoiI0YyRThENSIsIm5hbWUiOiJ3YXJtX2NyZWFtIiwicHJvcG9ydGlvbiI6MC4zNH0seyJoZXgiOiIjRkFGN0VGIiwibmFtZSI6ImNlcmFtaWNfd2hpdGUiLCJwcm9wb3J0aW9uIjowLjI2fSx7ImhleCI6IiNDOEE5N0UiLCJuYW1lIjoid2FybV9iZWlnZSIsInByb3BvcnRpb24iOjAuMjR9LHsiaGV4IjoiIzhDNkE0QSIsIm5hbWUiOiJiZXZlcmFnZV9icm93biIsInByb3BvcnRpb24iOjAuMTZ9XSwiY29sb3Jfc3BhY2UiOiJzUkdCIiwiY2F0ZWdvcnkiOiJpbGx1c3RyYXRpb24iLCJtb29kIjpbImNvenkiLCJjYWxtIl0sImxpZ2h0aW5nIjoiZGF5bGlnaHQiLCJ0b25lIjoid2FybSIsImNvbmZpZGVuY2UiOjAuOH0sInNwYXRpYWxfcmVsYXRpb25zIjpbeyJzdWJqZWN0X2lkIjoib2JqLWN1cC0wMSIsInByZWRpY2F0ZSI6Im9uIiwib2JqZWN0X2lkIjoib2JqLXNhdWNlci0wMSIsImNvbmZpZGVuY2UiOjAuOTJ9LHsic3ViamVjdF9pZCI6Im9iai1jdXAtMDEiLCJwcmVkaWNhdGUiOiJhYm92ZSIsIm9iamVjdF9pZCI6Im9iai10YWJsZS0wMSIsImNvbmZpZGVuY2UiOjAuOTN9XSwiZGVwdGgiOnsiZGVwdGhfb3JkZXIiOlsib2JqLWN1cC0wMSIsIm9iai1zYXVjZXItMDEiLCJvYmotdGFibGUtMDEiXSwibWV0aG9kIjoibW9ub2N1bGFyX2VzdGltYXRpb24iLCJjb25maWRlbmNlIjowLjd9LCJleHRlbnNpb25zIjp7InhfZGVtb19ub3RpY2UiOnsiZGF0YV9zdGF0dXMiOiLnpLrkvosv6Jma5p6EIiwibm90ZSI6IuacrOivreS5ieWxguaJgOacieivhuWIq+Wtl+aute+8iOexu+WIqy/lnZDmoIcv572u5L+h5bqmL09DUiDmloflrZcv6aKc6ImyL+WFs+ezuy/po47moLzvvInlnYfkuLrnpLrkvosv6Jma5p6E77yM5LuF5ryU56S6IFNJRiB2MSDmoLzlvI/kuI7or7vlj5bmtYHnqIvvvIzkuI3ku6Pooajku7vkvZXnnJ/lrp4gQUkg6K+G5Yir57uT5p6c44CCIiwidGltZV9zb3VyY2UiOiJzaGVsbCBkYXRlIC1Jc2Vjb25kcyJ9fX1JxZTm",
  sample_ai: "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAABOElEQVR42u3YPQrCQBAF4JzPo3gIT+BFbDyFhbYBIRaCWIiIEhAhYGUgEJbExP2ZmZ2ND15jis37yGxWkj2v+6STAQCAKsD5mI/8/HpFNaBzhbw9ywiNNE4AgBHCCGGEMEI4iX3yuBSuiQ8Yaracz4bCgfEBvKvSpq5N2nUO+UYOQNW+YxAdIfInIL0HzCkK3wPe8xMEMOPxFqpLm4kMcE2nPQAAhAOq171N8gAnhl6AJQMA6k3savD/N0oI6C8+KcC4QSnA/iEAAMA090BibyGzZZLnwNAxzHgSA/AbwP5hiw8g92mRBBDz26gKwHa18A4JIKRAnX8FlLdTHRJAs5QEoLmTGUKAGXpA/x4CIQMUu3WskD0Bte3d9oC26kFvobilyc4BGyfr+uwAgQAAAAAAAAAAADHzAa10ftIED6IhAAAAAElFTkSuQmCCiVNJRg0KGgoAABGFeyJzY2hlbWFfdmVyc2lvbiI6IjEuMC4wIiwic2VtYW50aWNfaWQiOiJhMWIyYzNkNC0wMDAwLTQwMDAtODAwMC0wMDAwMDAwMDAwMDIiLCJwcm92ZW5hbmNlIjp7InBpcGVsaW5lX25hbWUiOiJb56S65L6LL+iZmuaehF0gc2lmLWRlbW8tcGlwZWxpbmUiLCJwaXBlbGluZV92ZXJzaW9uIjoiMS4wLjAiLCJyZWNvZ25pdGlvbl90aW1lIjoiMjAyNi0xMi0xMFQwNTowNTo1MiswODowMCIsImdsb2JhbF9jb25maWRlbmNlX3RocmVzaG9sZCI6MC41LCJtb2RlbHMiOlt7Im5hbWUiOiJb56S65L6LL+iZmuaehF0gZGVtby1jYXB0aW9uLW1vZGVsIiwidmVyc2lvbiI6ImV4YW1wbGUtb25seSIsInRhc2siOiJjYXB0aW9uIiwiY29uZmlkZW5jZV90aHJlc2hvbGQiOjAuNX0seyJuYW1lIjoiW+ekuuS+iy/omZrmnoRdIGRlbW8tZGV0ZWN0aW9uLW1vZGVsIiwidmVyc2lvbiI6ImV4YW1wbGUtb25seSIsInRhc2siOiJkZXRlY3Rpb24iLCJjb25maWRlbmNlX3RocmVzaG9sZCI6MC41fSx7Im5hbWUiOiJb56S65L6LL+iZmuaehF0gZGVtby1vY3ItbW9kZWwiLCJ2ZXJzaW9uIjoiZXhhbXBsZS1vbmx5IiwidGFzayI6Im9jciIsImNvbmZpZGVuY2VfdGhyZXNob2xkIjowLjZ9XX0sImltYWdlX3JlZiI6eyJ3aWR0aCI6NjQsImhlaWdodCI6NjQsImZvcm1hdCI6InBuZyIsInNoYTI1NiI6IjYyMmNiZDhkZTFkYzUyM2YxMjg1MjA2ZTYxNmY5Njk0ODI0ZmQzYmVlYTU3MGE3NzdjOGMxMWM5ZWJmYzcwOGUiLCJ1cmkiOiJkZW1vL2Jhc2UucG5nIn0sImNhcHRpb24iOnsic2hvcnQiOiLkuIDlj6rnmb3oibLpmbbnk7fmna/mlL7lnKjmnKjmoYzkuIrvvIzmna/nop/nm7jooazvvIzmna/lj6PljYfotbfng63msJQiLCJkZXRhaWxlZCI6IlvnpLrkvosv6Jma5p6EXSDlrqTlhoXmoYzpnaLlnLrmma/vvJrkuIDlj6rnmb3oibLpmbbnk7fmna/lsYXkuK3mlL7lnKjmtYXmnKjoibLmoYzpnaLkuIrvvIzkuIvmlrnmnInkuIDlj6rmtYXoibLmna/nop/vvIzlj7PkvqfmmK/njq/lvaLmna/miorvvIzmna/lj6Plj6/op4Hppa7lk4HmtrLpnaLvvIzkuIrmlrnkuInnvJXng63msJTjgILmnKzlm77nlLHmoIflh4blupPku6PnoIHnu5jliLbvvIzkuI3lrZjlnKjnnJ/lrp7mi43mkYTlr7nosaHjgIIiLCJ0YWdzIjpbImluZG9vciIsImN1cCIsInRhYmxlIiwic2F1Y2VyIiwic3RlYW0iXSwiY29uZmlkZW5jZSI6MC45M30sIm9iamVjdHMiOlt7ImlkIjoib2JqLWN1cC0wMSIsImNhdGVnb3J5IjoiY3VwIiwiY29uZmlkZW5jZSI6MC45NSwiYmJveF8yZCI6eyJmb3JtYXQiOiJ4eXh5IiwiY29vcmRzX25vcm0iOlswLjEsMC4xMSwwLjg1LDAuNzNdLCJjb29yZHNfcHgiOls2LDcsNTUsNDddfSwiYXR0cmlidXRlcyI6WyJjZXJhbWljIiwid2hpdGUiLCJ3aXRoX2hhbmRsZSJdfSx7ImlkIjoib2JqLXRhYmxlLTAxIiwiY2F0ZWdvcnkiOiJ0YWJsZSIsImNvbmZpZGVuY2UiOjAuODksImJib3hfMmQiOnsiZm9ybWF0IjoieHl4eSIsImNvb3Jkc19ub3JtIjpbMC4wLDAuNjcsMS4wLDEuMF0sImNvb3Jkc19weCI6WzAsNDMsNjMsNjNdfX0seyJpZCI6Im9iai1zYXVjZXItMDEiLCJjYXRlZ29yeSI6InNhdWNlciIsImNvbmZpZGVuY2UiOjAuODIsImJib3hfMmQiOnsiZm9ybWF0IjoieHl4eSIsImNvb3Jkc19ub3JtIjpbMC4xNywwLjY5LDAuOCwwLjgxXSwiY29vcmRzX3B4IjpbMTEsNDQsNTEsNTJdfX1dLCJvY3IiOnsiZGV0ZWN0ZWRfbGFuZ3VhZ2VzIjpbImVuIiwiemgtQ04iXSwidGV4dHMiOlt7ImlkIjoidHh0LTAxIiwiY29udGVudCI6Ik1VRyIsImxhbmd1YWdlIjoiZW4iLCJjb25maWRlbmNlIjowLjkxLCJiYm94XzJkIjp7ImZvcm1hdCI6Inh5eHkiLCJjb29yZHNfbm9ybSI6WzAuMywwLjM0LDAuNSwwLjQ1XSwiY29vcmRzX3B4IjpbMTksMjIsMzIsMjldfSwidGV4dF90eXBlIjoibGFiZWwifSx7ImlkIjoidHh0LTAyIiwiY29udGVudCI6Iuadr+WtkCIsImxhbmd1YWdlIjoiemgtQ04iLCJjb25maWRlbmNlIjowLjg4LCJiYm94XzJkIjp7ImZvcm1hdCI6Inh5eHkiLCJjb29yZHNfbm9ybSI6WzAuMzUsMC41LDAuNTUsMC42MV0sImNvb3Jkc19weCI6WzIyLDMyLDM1LDM5XX0sInRleHRfdHlwZSI6ImxhYmVsIn1dfSwidmlzdWFsX3N0eWxlIjp7ImRvbWluYW50X2NvbG9ycyI6W3siaGV4IjoiI0YyRThENSIsIm5hbWUiOiJ3YXJtX2NyZWFtIiwicHJvcG9ydGlvbiI6MC4zNH0seyJoZXgiOiIjRkFGN0VGIiwibmFtZSI6ImNlcmFtaWNfd2hpdGUiLCJwcm9wb3J0aW9uIjowLjI2fSx7ImhleCI6IiNDOEE5N0UiLCJuYW1lIjoid2FybV9iZWlnZSIsInByb3BvcnRpb24iOjAuMjR9LHsiaGV4IjoiIzhDNkE0QSIsIm5hbWUiOiJiZXZlcmFnZV9icm93biIsInByb3BvcnRpb24iOjAuMTZ9XSwiY29sb3Jfc3BhY2UiOiJzUkdCIiwiY2F0ZWdvcnkiOiJpbGx1c3RyYXRpb24iLCJtb29kIjpbImNvenkiLCJjYWxtIl0sImxpZ2h0aW5nIjoiZGF5bGlnaHQiLCJ0b25lIjoid2FybSIsImNvbmZpZGVuY2UiOjAuOH0sInNwYXRpYWxfcmVsYXRpb25zIjpbeyJzdWJqZWN0X2lkIjoib2JqLWN1cC0wMSIsInByZWRpY2F0ZSI6Im9uIiwib2JqZWN0X2lkIjoib2JqLXNhdWNlci0wMSIsImNvbmZpZGVuY2UiOjAuOTJ9LHsic3ViamVjdF9pZCI6Im9iai1jdXAtMDEiLCJwcmVkaWNhdGUiOiJhYm92ZSIsIm9iamVjdF9pZCI6Im9iai10YWJsZS0wMSIsImNvbmZpZGVuY2UiOjAuOTN9XSwiZGVwdGgiOnsiZGVwdGhfb3JkZXIiOlsib2JqLWN1cC0wMSIsIm9iai1zYXVjZXItMDEiLCJvYmotdGFibGUtMDEiXSwibWV0aG9kIjoibW9ub2N1bGFyX2VzdGltYXRpb24iLCJjb25maWRlbmNlIjowLjd9LCJleHRlbnNpb25zIjp7InhfZGVtb19ub3RpY2UiOnsiZGF0YV9zdGF0dXMiOiLnpLrkvosv6Jma5p6EIiwibm90ZSI6IuacrOivreS5ieWxguaJgOacieivhuWIq+Wtl+aute+8iOexu+WIqy/lnZDmoIcv572u5L+h5bqmL09DUiDmloflrZcv6aKc6ImyL+WFs+ezuy/po47moLzvvInlnYfkuLrnpLrkvosv6Jma5p6E77yM5LuF5ryU56S6IFNJRiB2MSDmoLzlvI/kuI7or7vlj5bmtYHnqIvvvIzkuI3ku6Pooajku7vkvZXnnJ/lrp4gQUkg6K+G5Yir57uT5p6c44CCIiwidGltZV9zb3VyY2UiOiJzaGVsbCBkYXRlIC1Jc2Vjb25kcyJ9LCJ4X2FpX2VuY29kaW5nIjp7InZlcnNpb24iOiIxLjAuMCIsImludGVudF90eXBlIjoiZ2VuZXJhdGlvbl9pbnRlbnQiLCJnZW5lcmF0aW9uX2ludGVudCI6eyJwcm9tcHQiOiLnpLrkvosv6Jma5p6E77ya5LiA5Y+q55m96Imy6Zm255O35p2v5pS+5Zyo5pyo5qGM5LiK77yM5p2v56Kf55u46KGs77yM5p2v5Y+j5Y2H6LW354Ot5rCU77yM5pqW5YWJ6IO254mH6LSo5oSf77yM5rWF5pmv5rexIiwibmVnYXRpdmVfcHJvbXB0Ijoi56S65L6LL+iZmuaehO+8muaooeeziu+8jOeVuOW9ou+8jOWkmuS9meiCouS9k++8jOawtOWNsCIsInNlZWQiOjEyMzQ1Njc4OSwibW9kZWwiOnsibmFtZSI6IuekuuS+iy/omZrmnoQtU3RhYmxlIERpZmZ1c2lvbiBYTCIsInZlcnNpb24iOiLnpLrkvosv6Jma5p6ELTEuMC4zIn0sInNhbXBsZXIiOiLnpLrkvosv6Jma5p6ELURQTSsrIDJNIEthcnJhcyIsInN0ZXBzIjozMCwiY2ZnX3NjYWxlIjo3LjUsImdlbmVyYXRpb25fdGltZSI6IjIwMjYtMTItMTBUMDU6MDU6NTIrMDg6MDAifSwiZGVjb2RlX3Byb2ZpbGUiOnsiZGVjb2RlX2luc3RydWN0aW9uIjoi56S65L6LL+iZmuaehO+8muivu+WPluacrOWbvuivreS5ieWxgueahCBjYXB0aW9uLnNob3J0IOS4jiBvYmplY3RzW10uY2F0ZWdvcnnvvIzmjInpobrluo/mi7zmjqXkuLrkuIDlj6XkuK3mlofmj4/ov7DvvJvlj6rlgZrmlofmnKzor7vlj5bkuI7mi7zoo4XvvIzkuI3osIPnlKjku7vkvZXlpJbpg6jmnI3liqHjgIIiLCJ0YXJnZXRfbW9kZWxfcHJvbXB0Ijoi56S65L6LL+iZmuaehO+8muS9oOaYr+S4gOWQjeWbvueJh+aPj+i/sOWKqeaJi+OAguagueaNruaPkOS+m+eahOivreS5ieWxguWtl+aute+8jOi+k+WHuuS4gOautei/nui0r+eahOS4reaWh+WcuuaZr+ivtOaYju+8jOS4jeimgee8lumAoOWtl+auteS4reS4jeWtmOWcqOeahOe7huiKguOAgui+k+WFpe+8mnt7Y2FwdGlvbi5zaG9ydH1977ybe3tvYmplY3RzfX0iLCJvdXRwdXRfZXhwZWN0YXRpb24iOnsiZGVzY3JpcHRpb24iOiLnpLrkvosv6Jma5p6E77ya6L6T5Ye65LiA5q61IDIwMCDlrZfku6XlhoXnmoTkuK3mloflnLrmma/or7TmmI7vvIzkuI3mt7vliqDmnKrmoIfms6jlhoXlrrkiLCJmb3JtYXQiOiJwbGFpbl90ZXh0IiwibGFuZ3VhZ2UiOiJ6aC1DTiIsIm1heF9sZW5ndGgiOjIwMH19LCJkYXRhX3N0YXR1cyI6ImV4YW1wbGUiLCJleGFtcGxlX25vdGljZSI6IuekuuS+iy/omZrmnoTvvJrmnKzlnZflhajpg6jnlJ/miJDlj4LmlbDvvIjmj5DnpLror40v56eN5a2QL+aooeWeiy/ph4fmoLflmagv5q2l5pWwL0NGR++8ieS4juino+eggeacn+acm+Wdh+S4uue7k+aehOa8lOekuuWAvO+8jOS4jeS7o+ihqOS7u+S9leecn+WuniBBSSDnlJ/miJDorrDlvZXjgIIifX19bEESmA==",
  ai_full: "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAABOElEQVR42u3YPQrCQBAF4JzPo3gIT+BFbDyFhbYBIRaCWIiIEhAhYGUgEJbExP2ZmZ2ND15jis37yGxWkj2v+6STAQCAKsD5mI/8/HpFNaBzhbw9ywiNNE4AgBHCCGGEMEI4iX3yuBSuiQ8Yaracz4bCgfEBvKvSpq5N2nUO+UYOQNW+YxAdIfInIL0HzCkK3wPe8xMEMOPxFqpLm4kMcE2nPQAAhAOq171N8gAnhl6AJQMA6k3savD/N0oI6C8+KcC4QSnA/iEAAMA090BibyGzZZLnwNAxzHgSA/AbwP5hiw8g92mRBBDz26gKwHa18A4JIKRAnX8FlLdTHRJAs5QEoLmTGUKAGXpA/x4CIQMUu3WskD0Bte3d9oC26kFvobilyc4BGyfr+uwAgQAAAAAAAAAAADHzAa10ftIED6IhAAAAAElFTkSuQmCCiVNJRg0KGgoAAAnZeyJjYXB0aW9uIjp7InNob3J0Ijoi6KGX5pmv6KGM5Lq65LiO6L2m6L6GIiwiZGV0YWlsZWQiOiLkuIDlkI3ooYzkurrkuI7kuIDovobmsb3ovabkvY3kuo7ooZfpgZPkuIrvvIzog4zmma/kuLrlu7rnrZHkuI7lpKnnqbrvvIzoh6rnhLblhYnnhafmmI7jgIIiLCJ0YWdzIjpbInN0cmVldCIsIm91dGRvb3IiLCJwZXJzb24iLCJ2ZWhpY2xlIl0sImNvbmZpZGVuY2UiOjAuOTJ9LCJvYmplY3RzIjpbeyJpZCI6Im8xIiwiY2F0ZWdvcnkiOiJwZXJzb24iLCJjb25maWRlbmNlIjowLjk0LCJiYm94XzJkIjp7ImNvb3Jkc19ub3JtIjpbMC4xMiwwLjE4LDAuMzQsMC44Ml0sImZvcm1hdCI6Inh5eHkifSwiYXR0cmlidXRlcyI6WyJoZWFkIiwiYm9keSIsImhhbmRzIiwiZmVldCJdfSx7ImlkIjoibzIiLCJjYXRlZ29yeSI6InZlaGljbGUiLCJjb25maWRlbmNlIjowLjg5LCJiYm94XzJkIjp7ImNvb3Jkc19ub3JtIjpbMC40NSwwLjQsMC43OCwwLjddLCJmb3JtYXQiOiJ4eXh5In0sImF0dHJpYnV0ZXMiOlsiYm9keSIsIndoZWVscyJdfV0sImZhY2VzIjpbeyJpZCI6ImYxIiwiY29uZmlkZW5jZSI6MC45MSwiYmJveF8yZCI6eyJjb29yZHNfbm9ybSI6WzAuMTUsMC4xOSwwLjI0LDAuM10sImZvcm1hdCI6Inh5eHkifSwiYXR0cmlidXRlcyI6WyJnbGFzc2VzIiwibW91dGgiXX1dLCJvY3IiOnsidGV4dHMiOlt7ImlkIjoidDEiLCJjb250ZW50IjoiU1RPUCIsImxhbmd1YWdlIjoiZW4iLCJjb25maWRlbmNlIjowLjk3LCJiYm94XzJkIjp7ImNvb3Jkc19ub3JtIjpbMC42LDAuMSwwLjcsMC4xNV0sImZvcm1hdCI6Inh5eHkifX0seyJpZCI6InQyIiwiY29udGVudCI6IuS4u+ihlyIsImxhbmd1YWdlIjoiemgtQ04iLCJjb25maWRlbmNlIjowLjg4LCJiYm94XzJkIjp7ImNvb3Jkc19ub3JtIjpbMC4xNywwLjgsMC41LDAuOTVdLCJmb3JtYXQiOiJ4eXh5In19XX0sImV4dGVuc2lvbnMiOnsieF9vYmplY3RfcGFydHMiOnsibzEiOnsiY2F0ZWdvcnkiOiJwZXJzb24iLCJwYXJ0cyI6eyJoZWFkIjoicHJlc2VudCIsImJvZHkiOiJwcmVzZW50IiwiaGFuZHMiOiJwcmVzZW50IiwiZmVldCI6InByZXNlbnQifX19LCJ4X2FpX2VuY29kaW5nIjp7InZlcnNpb24iOiIxLjAuMCIsImludGVudF90eXBlIjoiZ2VuZXJhdGlvbl9pbnRlbnQiLCJnZW5lcmF0aW9uX2ludGVudCI6eyJwcm9tcHQiOiLnpLrkvovmna/lrZAiLCJzZWVkIjo0MiwibW9kZWwiOnsibmFtZSI6IkFueVZlbmRvckdlbiIsInZlcnNpb24iOiIyLjAifSwic2FtcGxlciI6ImV1bGVyIiwic3RlcHMiOjIwLCJjZmdfc2NhbGUiOjMuNSwiZ2VuZXJhdGlvbl90aW1lIjoiMjAyNi0xMi0xMlQwNjoxMDowMCswODowMCJ9LCJkZWNvZGVfcHJvZmlsZSI6eyJkZWNvZGVfaW5zdHJ1Y3Rpb24iOiLor7vlj5YgY2FwdGlvbi5zaG9ydCDkuI7nlJ/miJDmhI/lm77vvIzmjIkgVDUg5Y+j5b6E6L6T5Ye65Zy65pmv6K+05piO77yb5pys6K6w5b2V55qEIG9iamVjdHMvZmFjZXMvb2NyL2Jib3gg55Sx55Sf5Zu+5qih5Z6L6Ieq5oql5Lyw6K6h77yM6Z2e6KeG6KeJ5qOA5rWL57uT5p6c77yM5LiN5b6X5L2c6K+G5Yir6K+B5o2u44CCIiwidGFyZ2V0X21vZGVsX3Byb21wdCI6IuS7heS+neaNruivreS5ieWxguWtl+autei+k+WHuui/nui0r+ivtOaYju+8jOS4jee8lumAoOWtl+auteS4reS4jeWtmOWcqOeahOe7huiKguOAgui+k+WFpe+8mnt7Y2FwdGlvbi5zaG9ydH1977ybe3tnZW5lcmF0aW9uX2ludGVudC5wcm9tcHR9fSIsIm91dHB1dF9leHBlY3RhdGlvbiI6eyJkZXNjcmlwdGlvbiI6Iui+k+WHuuS4gOautSAyMDAg5a2X5Lul5YaF55qE5Lit5paH5Zy65pmv6K+05piO77yM5LiN5re75Yqg5pyq5qCH5rOo5YaF5a65IiwiZm9ybWF0IjoicGxhaW5fdGV4dCIsImxhbmd1YWdlIjoiemgtQ04iLCJtYXhfbGVuZ3RoIjoyMDB9fSwiZGF0YV9zdGF0dXMiOiJleGFtcGxlIiwiZXhhbXBsZV9ub3RpY2UiOiLnpLrkvosv6Jma5p6E77ya5pys6K6w5b2V5LuF5ryU56S65a2X5q6157uT5p6E77yM5LiN5Luj6KGo55yf5a6e6K+G5Yir57uT5p6cIiwic2VtYW50aWNfc291cmNlX25vdGljZSI6Im9iamVjdHMvYmJveCDnlLHnlJ/lm77mqKHlnovoh6rmiqXkvLDorqHvvIzpnZ7op4bop4nmo4DmtYvnu5PmnpzvvIzkuI3lvpfkvZzor4bliKvor4Hmja4ifX0sInNjaGVtYV92ZXJzaW9uIjoiMS4wLjAiLCJwcm92ZW5hbmNlIjp7InBpcGVsaW5lX25hbWUiOiJzaWYtYWktc2VtYW50aWMiLCJwaXBlbGluZV92ZXJzaW9uIjoiMS4wLjAiLCJyZWNvZ25pdGlvbl90aW1lIjoiMjAyNi0xMi0xMlQwNjoxMDowMCswODowMCIsIm1vZGVscyI6W3sibmFtZSI6IkFueVZlbmRvckdlbiIsInZlcnNpb24iOiIyLjAiLCJ0YXNrIjoiY2xhc3NpZmljYXRpb24iLCJjb25maWRlbmNlX3RocmVzaG9sZCI6MH1dfSwiaW1hZ2VfcmVmIjp7IndpZHRoIjo2NCwiaGVpZ2h0Ijo2NCwiZm9ybWF0IjoicG5nIiwic2hhMjU2IjoiNjIyY2JkOGRlMWRjNTIzZjEyODUyMDZlNjE2Zjk2OTQ4MjRmZDNiZWVhNTcwYTc3N2M4YzExYzllYmZjNzA4ZSJ9fVA5yMc="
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
  // 叠加：编码侧自报声明（T46 semantic_source_notice）——醒目 warn 样式，取不到就不展示，不伪造文案。
  if (typeof block.semantic_source_notice === "string" && block.semantic_source_notice.trim())
    html += '<div class="ai-source-notice"><strong>【来源声明】</strong>'+esc(block.semantic_source_notice)+'</div>';
  // 叠加：data_status 徽章（real=普通徽章 / example=警示徽章），保留下方既有 example_notice 横幅逻辑。
  if (block.data_status === "real")
    html += '<div class="row" style="margin-bottom:8px"><span class="badge">data_status: real</span><span class="hint">声明为真实生成记录</span></div>';
  else if (block.data_status === "example")
    html += '<div class="row" style="margin-bottom:8px"><span class="badge badge-warn">data_status: example</span><span class="hint">示例/虚构，不代表真实识别结果</span></div>';
  else if (block.data_status !== undefined && block.data_status !== null)
    html += '<div class="row" style="margin-bottom:8px"><span class="badge badge-warn">data_status: '+esc(block.data_status)+'</span><span class="hint">非标准取值，按未声明处理</span></div>';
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
  // 叠加：三项新能力随每次 renderAll 刷新（全部自包含、可软降级）
  $("secParts").innerHTML = renderPartsCheck(s);
  $("secSync").innerHTML = renderSyncCheck(s);
  renderSvgPanel(s);
  $("rawJson").textContent = JSON.stringify(s, null, 2);
  $("fastResult").innerHTML = "";
  $("results").style.display = "block";
}
function handleBytes(bytes, name){
  hideError();
  try {
    var result = decodeSIF(bytes);
    currentSemantic = result.semantic;
    // 图操作桥接：缓存当前完整 SIF 与底图字节（叠加，不改变既有解析/渲染逻辑）
    currentSifBytes = bytes; currentImageBytes = result.imageBytes;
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
    var label = (key === "sample" ? "demo/sample.sif" : "demo/sample_ai.sif")+"（内置示例/虚构）";
    handleBytes(bytes, label);
  } catch(e){ showError("not_sif", "非合法 .sif：内置示例解码失败（"+e.message+"）"); }
}
// 叠加：内置 AI 完整语义样例（来自 demo/_ai_semantic/example_semantic.sif，标注示例/虚构）
function loadDemoFull(){
  try {
    var bytes = b64ToBytes(DEMOS.ai_full);
    handleBytes(bytes, "demo/_ai_semantic/example_semantic.sif（内置示例/虚构）");
  } catch(e){ showError("not_sif", "非合法 .sif：AI 完整语义示例解码失败（"+e.message+"）"); }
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
/* ============================================================
   SIF 图操作（叠加，见 data/T41）
   纯 JS：SHA-256 / encodeSIF / bbox 几何变换 / canvas 像素变换。
   口径对齐 Rust：lib.rs::transform_coords_norm(1160-1206)、rebase_image_bytes_impl(1303-1385)。
   ============================================================ */
var currentImageBytes = null;   // 当前展示的底图字节（随每次操作更新）
var currentSifBytes = null;     // 当前完整 .sif 字节（用于还原与下载）
var opResultBytes = null;       // 操作产出的新 .sif 字节
var opActive = "rescale";
var OP_FIELDS = {
  rescale: [["width","新宽度",512],["height","新高度",512]],
  crop:    [["x0","窗口 x0 (0-1)",0],["y0","窗口 y0 (0-1)",0],["x1","窗口 x1 (0-1)",0.5],["y1","窗口 y1 (0-1)",0.5],["width","输出宽度",256],["height","输出高度",256]],
  rotate:  [["deg","角度",["90","180","270"]]],
  flip:    [["axis","轴",["h","v"]]],
  update:  [["patch","语义补丁 JSON（顶层字段；image_ref/extensions 被忽略）",'{"caption":{"short":"新标题"}}']]
};

/* ---- SHA-256（FIPS 180-4，零依赖，与 Rust 手写版同口径）---- */
var SHA_K = [
  0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
  0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
  0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
  0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
  0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
  0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
  0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
  0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
function rotr(x,n){ return ((x>>>n) | (x<<(32-n)))>>>0; }
function sha256Hex(bytes){
  var H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
  var len=bytes.length, bitLo=len*8, bitHi=Math.floor(bitLo/4294967296); bitLo=bitLo>>>0;
  var total=((len+9+63)>>6)<<6;
  var m=new Uint8Array(total); m.set(bytes); m[len]=0x80;
  m[total-8]=(bitHi>>>24)&255; m[total-7]=(bitHi>>>16)&255; m[total-6]=(bitHi>>>8)&255; m[total-5]=bitHi&255;
  m[total-4]=(bitLo>>>24)&255; m[total-3]=(bitLo>>>16)&255; m[total-2]=(bitLo>>>8)&255; m[total-1]=bitLo&255;
  for (var off=0; off<total; off+=64){
    var w=new Array(64);
    for (var i=0;i<16;i++) w[i]=(((m[off+i*4]<<24)|(m[off+i*4+1]<<16)|(m[off+i*4+2]<<8)|m[off+i*4+3]))>>>0;
    for (i=16;i<64;i++){
      var s0=(rotr(w[i-15],7)^rotr(w[i-15],18)^(w[i-15]>>>3))>>>0;
      var s1=(rotr(w[i-2],17)^rotr(w[i-2],19)^(w[i-2]>>>10))>>>0;
      w[i]=(w[i-16]+s0+w[i-7]+s1)>>>0;
    }
    var a=H[0],b=H[1],c=H[2],d=H[3],e=H[4],f=H[5],g=H[6],h=H[7];
    for (i=0;i<64;i++){
      var S1=(rotr(e,6)^rotr(e,11)^rotr(e,25))>>>0;
      var ch=((e&f)^((~e)&g))>>>0;
      var t1=(h+S1+ch+SHA_K[i]+w[i])>>>0;
      var S0=(rotr(a,2)^rotr(a,13)^rotr(a,22))>>>0;
      var maj=((a&b)^(a&c)^(b&c))>>>0;
      var t2=(S0+maj)>>>0;
      h=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=a;a=(t1+t2)>>>0;
    }
    H[0]=(H[0]+a)>>>0;H[1]=(H[1]+b)>>>0;H[2]=(H[2]+c)>>>0;H[3]=(H[3]+d)>>>0;
    H[4]=(H[4]+e)>>>0;H[5]=(H[5]+f)>>>0;H[6]=(H[6]+g)>>>0;H[7]=(H[7]+h)>>>0;
  }
  return H.map(function(x){ var s=(x>>>0).toString(16); while(s.length<8) s="0"+s; return s; }).join("");
}

/* ---- encodeSIF：底图 + MAGIC + 4B BE len + payload + 4B BE CRC32 ---- */
function writeU32BE(arr,off,v){ arr[off]=(v>>>24)&255; arr[off+1]=(v>>>16)&255; arr[off+2]=(v>>>8)&255; arr[off+3]=v&255; }
function encodeSIF(imageBytes, semantic){
  var payload = new TextEncoder().encode(JSON.stringify(semantic));
  var out = new Uint8Array(imageBytes.length + TRAILER_OVERWRITE_LEN(payload.length));
  out.set(imageBytes,0);
  out.set(MAGIC, imageBytes.length);
  writeU32BE(out, imageBytes.length+MAGIC_LEN, payload.length);
  out.set(payload, imageBytes.length+HEADER_OVERHEAD);
  writeU32BE(out, imageBytes.length+HEADER_OVERHEAD+payload.length, crc32(payload));
  return out;
}
function TRAILER_OVERWRITE_LEN(payloadLen){ return TRAILER_OVERHEAD + payloadLen; }

/* ---- bbox 几何变换（严格照搬 Rust transform_coords_norm）---- */
function coordVal(v){ var n=Number(v); return Math.round(n*1e10)/1e10; }
function clamp01(v){ return Math.max(0, Math.min(1, v)); }
function transformCoordsNorm(arr, op, params){
  if (!Array.isArray(arr) || arr.length!==4 || !arr.every(isNum)) return null;
  var x0=arr[0],y0=arr[1],x1=arr[2],y1=arr[3], n;
  if (op==="crop"){
    var w=params.window; if(!Array.isArray(w)||w.length!==4) return null;
    var a=w[0],b=w[1],c=w[2],d=w[3]; if(!(c>a&&d>b)) return null;
    n=[clamp01((x0-a)/(c-a)),clamp01((y0-b)/(d-b)),clamp01((x1-a)/(c-a)),clamp01((y1-b)/(d-b))];
  } else if (op==="rotate"){
    if(params.deg===90) n=[1-y1,x0,1-y0,x1];
    else if(params.deg===180) n=[1-x1,1-y1,1-x0,1-y0];
    else if(params.deg===270) n=[y0,1-x1,y1,1-x0];
    else return null;
  } else if (op==="flip"){
    if(params.axis==="h") n=[1-x1,y0,1-x0,y1];
    else if(params.axis==="v") n=[x0,1-y1,x1,1-y0];
    else return null;
  } else n=[x0,y0,x1,y1];
  return n.map(coordVal);
}
function applyBboxOps(value, op, params){
  var count=0;
  if (Array.isArray(value)){ for(var i=0;i<value.length;i++) count+=applyBboxOps(value[i],op,params); return count; }
  if (!isPlainObject(value)) return 0;
  Object.keys(value).forEach(function(k){
    if (k==="bbox_2d" && isPlainObject(value[k]) && Array.isArray(value[k].coords_norm)){
      var next=transformCoordsNorm(value[k].coords_norm, op, params);
      if (next){ value[k].coords_norm=next; count++; }
    } else count+=applyBboxOps(value[k],op,params);
  });
  return count;
}
function currentSyncValue(root){
  var ir=isPlainObject(root.image_ref)?root.image_ref:{};
  return {width:ir.width===undefined?null:ir.width, height:ir.height===undefined?null:ir.height,
          sha256:ir.sha256||null, format:ir.format||null};
}
function writeHistory(ext, record, policy){
  if (policy==="none"){ delete ext.x_image_ops; return; }
  if (policy==="last"){ ext.x_image_ops=[record]; return; }
  if (!Array.isArray(ext.x_image_ops)) ext.x_image_ops=[];
  ext.x_image_ops.push(record);
}

/* ---- canvas 像素变换：返回新底图 Uint8Array（PNG）---- */
function loadImageBytes(bytes, mime){
  return new Promise(function(resolve,reject){
    var blob=new Blob([bytes],{type:mime||"image/png"});
    var url=URL.createObjectURL(blob);
    var img=new Image();
    img.onload=function(){ resolve({img:img,url:url}); };
    img.onerror=function(){ URL.revokeObjectURL(url); reject(new Error("底图解码失败（浏览器无法解析该图片格式）")); };
    img.src=url;
  });
}
function canvasToBytes(canvas){
  return new Promise(function(resolve){
    canvas.toBlob(function(blob){
      var fr=new FileReader();
      fr.onload=function(){ resolve(new Uint8Array(fr.result)); };
      fr.readAsArrayBuffer(blob);
    },"image/png");
  });
}
async function transformPixels(img, op, params){
  var sw=img.naturalWidth, sh=img.naturalHeight;
  var cw,ch;
  if (op==="rescale"){ cw=params.width; ch=params.height; }
  else if (op==="crop"){ cw=params.width; ch=params.height; }
  else if (op==="rotate"){ cw=(params.deg===90||params.deg===270)?sh:sw; ch=(params.deg===90||params.deg===270)?sw:sh; }
  else { cw=sw; ch=sh; }
  if (!(cw>0&&ch>0&&cw<=8192&&ch<=8192)) throw new Error("输出尺寸非法或超过 8192 上限");
  var canvas=document.createElement("canvas"); canvas.width=cw; canvas.height=ch;
  var ctx=canvas.getContext("2d");
  if (op==="rescale"){ ctx.drawImage(img,0,0,cw,ch); }
  else if (op==="crop"){
    var w=params.window;
    var sx=w[0]*sw, sy=w[1]*sh, swid=(w[2]-w[0])*sw, shgt=(w[3]-w[1])*sh;
    if(!(swid>0&&shgt>0)) throw new Error("裁剪窗口非法");
    ctx.drawImage(img,sx,sy,swid,shgt,0,0,cw,ch);
  } else if (op==="rotate"){
    ctx.translate(cw/2,ch/2); ctx.rotate(params.deg*Math.PI/180);
    ctx.drawImage(img,-sw/2,-sh/2);
  } else if (op==="flip"){
    if(params.axis==="h"){ ctx.translate(sw,0); ctx.scale(-1,1); }
    else { ctx.translate(0,sh); ctx.scale(1,-1); }
    ctx.drawImage(img,0,0);
  }
  return await canvasToBytes(canvas);
}

/* ---- 图操作编排：与 Rust rebase_image_bytes_impl 同流程 ---- */
async function runImageOp(){
  if (!currentSifBytes || !currentImageBytes){ showNotice("请先加载一个 .sif 文件"); return; }
  var policy=$("opHistory").value;
  var note=$("opNote").value || null;
  var out=$("opOutput");
  try {
    var opParams=collectOpParams();
    var op=opActive;
    var semantic=clone(currentSemantic);
    var oldW=(semantic.image_ref&&semantic.image_ref.width)||0;
    var oldH=(semantic.image_ref&&semantic.image_ref.height)||0;
    var oldSha=(semantic.image_ref&&semantic.image_ref.sha256)||"";
    var newBytes, fmt, w, h, bboxCount=0;

    if (op==="update"){
      newBytes=currentImageBytes.slice(); // 底图字节零改动
      var dims=imageDimensionsFromBytes(newBytes);
      fmt=dims.fmt; w=paramsWidthHint(opParams,dims.w); h=paramsHeightHint(opParams,dims.h);
      var merged=mergePatch(semantic, opParams.patch);
      semantic=merged;
    } else {
      var loaded=await loadImageBytes(currentImageBytes, detectMime(currentImageBytes));
      try {
        newBytes=await transformPixels(loaded.img, op, opParams);
      } finally { URL.revokeObjectURL(loaded.url); }
      fmt="png";
      var nd=imageDimensionsFromBytes(newBytes); w=nd.w; h=nd.h;
      bboxCount=applyBboxOps(semantic, op, opParams);
    }
    var sha=sha256Hex(newBytes);

    // 重算 image_ref（保留 uri/其他字段，仅覆盖客观元数据）
    if(!isPlainObject(semantic.image_ref)) semantic.image_ref={};
    semantic.image_ref.width=w; semantic.image_ref.height=h;
    semantic.image_ref.sha256=sha; semantic.image_ref.format=fmt;
    var synced=currentSyncValue(semantic);

    var record={
      op:op, params:opParams,
      old_width:oldW, old_height:oldH, old_sha256:oldSha,
      new_width:w, new_height:h, new_sha256:sha,
      bbox_policy: bboxCount>0 ? "coords_norm_remapped" : "coords_norm_passthrough",
      bbox_count:bboxCount,
      synced_image_ref:synced,
      note:note, generator:"sif_viewer::rebase_image_bytes"
    };
    if(!isPlainObject(semantic.extensions)) semantic.extensions={};
    writeHistory(semantic.extensions, record, policy);

    var encoded=encodeSIF(newBytes, semantic);
    var check=decodeSIF(encoded); // 自校验：新文件必须可被同一解析器读回
    currentImageBytes=newBytes;
    currentSifBytes=encoded;
    opResultBytes=encoded;
    currentSemantic=check.semantic;
    renderAll(check);
    $("opDownloadBtn").disabled=false;
    $("opResetBtn").disabled=false;
    out.className="op-output show";
    out.innerHTML='<span class="good">✓ 操作成功且回读校验通过</span><br>'+
      '<span class="key">operation:</span> '+esc(op)+' &nbsp; '+
      '<span class="key">history:</span> '+esc(policy)+' &nbsp; '+
      '<span class="key">bbox_count:</span> '+bboxCount+'<br>'+
      '<span class="key">image_ref:</span> '+w+'×'+h+' '+esc(fmt)+' sha256='+esc(sha.slice(0,16))+'…<br>'+
      '<span class="key">payload:</span> '+(encoded.length-newBytes.length-TRAILER_OVERHEAD)+' B &nbsp; '+
      '<span class="key">total:</span> '+encoded.length+' B';
    setStatus(op+" 操作成功 · "+w+"×"+h+" · sha256 "+sha.slice(0,12)+"…","ok");
  } catch(err){
    out.className="op-output show";
    out.innerHTML='<span class="bad">✗ 操作失败：</span>'+esc(err.message||String(err));
    setStatus("图操作失败");
  }
}
function paramsWidthHint(p, dv){ return isNum(p.width)&&p.width>0?p.width:dv; }
function paramsHeightHint(p, dh){ return isNum(p.height)&&p.height>0?p.height:dh; }
function imageDimensionsFromBytes(b){
  if(b.length>=24 && b[0]===0x89&&b[1]===0x50&&b[2]===0x4e&&b[3]===0x47) return {w:readU32BE(b,16),h:readU32BE(b,20),fmt:"png"};
  if(b.length>=4 && b[0]===0xFF&&b[1]===0xD8) return {w:0,h:0,fmt:"jpeg"};
  return {w:0,h:0,fmt:"unknown"};
}
function mergePatch(semantic, patchText){
  var patch;
  try{ patch=JSON.parse(patchText); }
  catch(e){ throw new Error("语义补丁 JSON 解析失败："+e.message); }
  if(!isPlainObject(patch)) throw new Error("语义补丁顶层必须是 JSON object");
  var next=clone(semantic);
  Object.keys(patch).forEach(function(k){
    if(k==="image_ref"||k==="extensions") return;
    next[k]=clone(patch[k]);
  });
  return next;
}
function collectOpParams(){
  var f=$("opFields");
  function num(name){ var el=f.querySelector('[data-f="'+name+'"]'); if(!el) return undefined; var v=parseFloat(el.value); return isFinite(v)?v:undefined; }
  if(opActive==="rescale") return {width:num("width"),height:num("height")};
  if(opActive==="crop") return {window:[num("x0"),num("y0"),num("x1"),num("y1")],width:num("width"),height:num("height")};
  if(opActive==="rotate"){ var el=f.querySelector('[data-f="deg"]'); return {deg:parseInt(el.value,10)}; }
  if(opActive==="flip"){ var el2=f.querySelector('[data-f="axis"]'); return {axis:el2.value}; }
  if(opActive==="update"){ var el3=f.querySelector('[data-f="patch"]'); return {patch:el3.value}; }
  return {};
}
function renderOpFields(){
  var defs=OP_FIELDS[opActive]||[];
  $("opFields").innerHTML=defs.map(function(d){
    var name=d[0],label=d[1],def=d[2];
    if(Array.isArray(def)){
      return '<div><label>'+esc(label)+'</label><select data-f="'+name+'">'+def.map(function(x){return '<option value="'+esc(x)+'">'+esc(x)+'</option>';}).join("")+'</select></div>';
    }
    if(name==="patch"){
      return '<div style="grid-column:1/-1"><label>'+esc(label)+'</label><textarea class="patch-area" data-f="patch">'+esc(def)+'</textarea></div>';
    }
    return '<div><label>'+esc(label)+'</label><input type="number" step="any" data-f="'+name+'" value="'+esc(String(def))+'"></div>';
  }).join("");
}
function resetToOriginal(){
  if(!currentSifBytes) return;
  handleBytes(currentSifBytes,"原始 .sif（已还原）");
  opResultBytes=null;
  $("opDownloadBtn").disabled=true;
  $("opResetBtn").disabled=true;
  $("opOutput").className="op-output";
}
function downloadOpResult(){
  if(!opResultBytes){ showNotice("请先应用一次操作"); return; }
  var blob=new Blob([opResultBytes],{type:"application/octet-stream"});
  var url=URL.createObjectURL(blob);
  var a=document.createElement("a");
  a.href=url; a.download="edited.sif"; document.body.appendChild(a); a.click();
  document.body.removeChild(a); setTimeout(function(){URL.revokeObjectURL(url);},1000);
}

/* ============================================================
   叠加能力：AI 完整语义 / 对象部件字典软校验 / 改图同步检查 / SVG 导出预览
   全部自包含、零网络请求、可软降级；不改动既有解析、校验、渲染与图操作函数。
   口径来源：rust/sif-core/src/lib.rs（OBJECT_PART_DICT 2269 / check_object_parts 2466 /
   export_svg_bytes 3179 / encode_ai_semantic 3911）。
   ============================================================ */

/* ---------- A2. 对象部件字典（逐条抄自 Rust OBJECT_PART_DICT / ALIASES）---------- */
var OBJECT_PARTS_DICT_VERSION_JS = "1.0.0";
var OBJECT_PART_DICT_JS = [
  ["person",     ["head","body","hands","feet"],            ["arm","leg","neck"]],
  ["face",       ["glasses","mouth","ears","hairstyle"],    ["eyes","nose","eyebrows"]],
  ["animal",     ["head","body","legs","tail"],             ["ears","eyes"]],
  ["vehicle",    ["body","wheels"],                         ["windows","lights","doors"]],
  ["building",   ["body","roof","entrance"],                ["windows","floors"]],
  ["plant",      ["stem","leaves"],                         ["flowers","roots"]],
  ["food",       ["main_body"],                             ["packaging","garnish"]],
  ["electronic", ["body","screen_or_interface"],            ["buttons","ports","cables"]],
  ["background", ["scene_type","background_elements","lighting","color_tone"], ["weather","time_of_day","depth"]]
];
var OBJECT_PART_ALIASES_JS = [
  ["human","person"],["man","person"],["woman","person"],["people","person"],
  ["human_face","face"],["human-face","face"],["humanface","face"],
  ["cat","animal"],["dog","animal"],["pet","animal"],["bird","animal"],
  ["car","vehicle"],["automobile","vehicle"],["truck","vehicle"],["bus","vehicle"],
  ["house","building"],["home","building"],
  ["tree","plant"],["flower","plant"],
  ["dish","food"],["meal","food"],
  ["phone","electronic"],["computer","electronic"],["laptop","electronic"],
  ["scene","background"],["scenery","background"],["environment","background"],
  ["backdrop","background"],["setting","background"]
];
function normalizeObjectCategoryJS(c){ return String(c === null || c === undefined ? "" : c).trim().toLowerCase().replace(/-/g,"_"); }
function dictDefinitionJS(canonical){
  for (var i=0;i<OBJECT_PART_DICT_JS.length;i++) if (OBJECT_PART_DICT_JS[i][0] === canonical) return OBJECT_PART_DICT_JS[i];
  return null;
}
function canonicalObjectCategoryJS(category){
  var key = normalizeObjectCategoryJS(category);
  if (!key) return null;
  for (var i=0;i<OBJECT_PART_DICT_JS.length;i++) if (key === OBJECT_PART_DICT_JS[i][0]) return OBJECT_PART_DICT_JS[i][0];
  for (var j=0;j<OBJECT_PART_ALIASES_JS.length;j++){
    var al = OBJECT_PART_ALIASES_JS[j];
    if (key === normalizeObjectCategoryJS(al[0]) && dictDefinitionJS(al[1])) return al[1];
  }
  var keys = [];
  for (i=0;i<OBJECT_PART_DICT_JS.length;i++) keys.push([OBJECT_PART_DICT_JS[i][0], OBJECT_PART_DICT_JS[i][0]]);
  for (j=0;j<OBJECT_PART_ALIASES_JS.length;j++) keys.push([normalizeObjectCategoryJS(OBJECT_PART_ALIASES_JS[j][0]), OBJECT_PART_ALIASES_JS[j][1]]);
  keys.sort(function(a,b){ return b[0].length - a[0].length; });
  for (i=0;i<keys.length;i++){
    var cand = keys[i][0];
    if (key.indexOf(cand) === 0 && key.charAt(cand.length) === "_" && dictDefinitionJS(keys[i][1])) return keys[i][1];
  }
  return null;
}
function partsForCategoryJS(category){
  var canonical = canonicalObjectCategoryJS(category);
  if (!canonical) return null;
  var def = dictDefinitionJS(canonical);
  return def ? { required:def[1], optional:def[2], canonical:canonical } : null;
}
function pushUniqueJS(out, v){
  if (typeof v !== "string") return;
  v = v.trim();
  if (v && out.indexOf(v) < 0) out.push(v);
}
function collectStringArrayJS(v, out){
  if (Array.isArray(v)) v.forEach(function(x){ if (typeof x === "string") pushUniqueJS(out, x); });
}
function partDeclaredPresentJS(v){
  if (v === null || v === undefined) return false;
  if (typeof v === "boolean") return v;
  if (typeof v === "number") return isFinite(v) && v !== 0;
  if (typeof v === "string"){
    var s = v.trim().toLowerCase();
    return !!s && ["null","none","absent","missing","unknown","no","false","0"].indexOf(s) < 0;
  }
  return false;
}
function collectDeclaredPartsJS(v, out){
  if (!isPlainObject(v)) return;
  Object.keys(v).forEach(function(name){ if (partDeclaredPresentJS(v[name])) pushUniqueJS(out, name); });
}
function checkObjectPartsJS(semantic){
  var ext = isPlainObject(semantic.extensions) ? semantic.extensions : {};
  var declared = isPlainObject(ext.x_object_parts) ? ext.x_object_parts : null;
  var items = [], gaps = 0, unknown = 0;
  ["objects","faces"].forEach(function(group){
    var arr = Array.isArray(semantic[group]) ? semantic[group] : [];
    arr.forEach(function(obj, index){
      if (!isPlainObject(obj)) return;
      var declaredId = (typeof obj.id === "string" && obj.id.trim()) ? obj.id : null;
      var objectId = declaredId ? declaredId : (group+"["+index+"]");
      var category = null, categorySource = "none";
      if (typeof obj.category === "string" && obj.category.trim()){ category = obj.category.trim(); categorySource = "declared"; }
      else if (group === "faces"){ category = "face"; categorySource = "faces_group"; }
      var present = [];
      collectStringArrayJS(obj.attributes, present);
      if (declared && isPlainObject(declared[objectId])) collectDeclaredPartsJS(declared[objectId].parts, present);
      if (isPlainObject(obj.extensions) && isPlainObject(obj.extensions.x_object_parts))
        collectDeclaredPartsJS(obj.extensions.x_object_parts.parts, present);
      var def = category ? partsForCategoryJS(category) : null;
      var missing = [], optional = [], status = "unknown_category";
      if (def){
        missing = def.required.filter(function(p){ return present.indexOf(p) < 0; });
        present = present.filter(function(p){ return def.required.indexOf(p) >= 0 || def.optional.indexOf(p) >= 0; });
        optional = def.optional.slice();
        status = missing.length ? "needs_attention" : "ok";
      }
      if (status === "needs_attention") gaps++;
      if (status === "unknown_category") unknown++;
      items.push({
        object_id:objectId, id_from:declaredId?"id":"index", source:group, category:category,
        category_source:categorySource, dict_hit:!!def, missing_required:missing, present:present,
        optional:optional, status:status
      });
    });
  });
  var top = gaps > 0 ? "needs_attention" : (unknown > 0 ? "unknown_category" : "ok");
  return { dict_version:OBJECT_PARTS_DICT_VERSION_JS, checked:items.length, objects_with_gaps:gaps,
           unknown_categories:unknown, status:top, items:items };
}
function statusPillJS(st){
  var cls = st === "ok" ? "parts-ok" : (st === "needs_attention" ? "parts-needs" : "parts-unknown");
  return '<span class="parts-pill '+cls+'">'+esc(st)+'</span>';
}
function listCellJS(arr){
  return (Array.isArray(arr) && arr.length) ? esc(arr.join(", ")) : '<span class="muted">—</span>';
}
function renderPartsCheck(s){
  if (!isPlainObject(s)) return '<div class="empty">未携带语义层，无法做部件软校验</div>';
  var rep;
  try { rep = checkObjectPartsJS(s); }
  catch(e){ return '<div class="empty">部件软校验不可用（'+esc(e.message||String(e))+'），不影响其他分区</div>'; }
  var ext = isPlainObject(s.extensions) ? s.extensions : {};
  var html = '<p class="hint" style="margin:0 0 8px">本地复刻 Rust <code>check_object_parts</code>：只读，不改语义、不拒绝展示。present = 对象 attributes ∪ extensions.x_object_parts 中声明为 present 的部件 ∪ 对象自身 x_object_parts.parts。</p>';
  if (!isPlainObject(ext.x_object_parts))
    html += '<div class="degrade">未携带 <code>extensions.x_object_parts</code>：已按对象 <code>attributes</code> 软降级判定，不伪造部件声明、不抛错。</div>';
  html += '<table class="kv parts-summary">' +
    row("dict_version", '<span class="mono">'+esc(rep.dict_version)+'</span>') +
    row("checked", '<span class="num">'+rep.checked+'</span>') +
    row("objects_with_gaps", '<span class="num">'+rep.objects_with_gaps+'</span>') +
    row("unknown_categories", '<span class="num">'+rep.unknown_categories+'</span>') +
    row("status", statusPillJS(rep.status)) + '</table>';
  if (rep.checked === 0) return html + '<div class="empty">未携带 objects / faces 可校验对象，已软降级：不展示逐对象表。</div>';
  html += '<table class="parts"><thead><tr><th>object_id</th><th>source</th><th>category</th><th>status</th><th>present</th><th>missing_required</th><th>optional</th><th>dict_hit</th></tr></thead><tbody>';
  rep.items.forEach(function(it){
    html += '<tr><td class="mono">'+esc(it.object_id)+'</td><td>'+esc(it.source)+'</td><td>'+
      (it.category ? esc(it.category) : '<span class="muted">—</span>')+'</td><td>'+statusPillJS(it.status)+'</td><td>'+
      listCellJS(it.present)+'</td><td>'+listCellJS(it.missing_required)+'</td><td>'+listCellJS(it.optional)+
      '</td><td>'+(it.dict_hit?'<span class="bool">true</span>':'<span class="muted">false</span>')+'</td></tr>';
  });
  return html + '</tbody></table>';
}

/* ---------- B. 改图同步检查（本地只读） ---------- */
function renderSyncCheck(s){
  if (!isPlainObject(s)) return '<div class="empty">未携带语义层，无法做同步检查</div>';
  if (!currentImageBytes) return '<div class="empty">未加载底图字节，无法做同步检查</div>';
  var ir = isPlainObject(s.image_ref) ? s.image_ref : {};
  var declaredSha = (typeof ir.sha256 === "string" && SHA256_RE.test(ir.sha256)) ? ir.sha256 : null;
  var actualSha = sha256Hex(currentImageBytes);
  var dims;
  try { dims = imageDimensionsFromBytes(currentImageBytes); }
  catch(e){ dims = { w:0, h:0, fmt:"unknown" }; }
  var dimKnown = isNum(dims.w) && isNum(dims.h) && dims.w > 0 && dims.h > 0;
  var declaredDimKnown = isNum(ir.width) && ir.width > 0 && isNum(ir.height) && ir.height > 0;
  var shaMatch = declaredSha ? (declaredSha.toLowerCase() === actualSha.toLowerCase()) : null;
  var dimMatch = (dimKnown && declaredDimKnown) ? (dims.w === ir.width && dims.h === ir.height) : null;
  var cls, verdict, detail;
  if (!declaredSha){
    cls = "sync-missing"; verdict = "声明缺失：无法做字节一致性校验";
    detail = "image_ref.sha256 缺失或不是 64 位小写十六进制；仅展示实测值，不判定一致 / 失配。";
  } else if (shaMatch === false || dimMatch === false){
    cls = "sync-mismatch"; verdict = "失配：底图与声明不一致";
    detail = "底图已被改动，AI 信息可能过期：几何改动可走图操作同步，内容改动需模型重新识别后重封装。";
  } else if (!dimKnown || !declaredDimKnown){
    cls = "sync-missing"; verdict = "部分未知：SHA-256 一致，但尺寸无法比对";
    var why = [];
    if (!dimKnown) why.push("浏览器无法从当前底图字节读取尺寸（尺寸未知）");
    if (!declaredDimKnown) why.push("image_ref 声明尺寸缺失");
    detail = why.join("；")+"；按口径不算失配。";
  } else {
    cls = "sync-ok"; verdict = "一致：字节 SHA-256 与尺寸均匹配";
    detail = "当前底图字节与 image_ref 声明一致，未发现因底图改动导致的语义失配证据。";
  }
  var html = '<p class="hint" style="margin:0 0 8px">本地校验：当前底图字节 vs image_ref 声明。只读：不修改语义、不重封装、不下载；加载新文件 / 图操作后自动刷新。</p>';
  html += '<div class="sync-card '+cls+'"><div class="sync-verdict">'+esc(verdict)+'</div><div style="font-size:12px;margin-top:6px">'+esc(detail)+'</div></div>';
  html += '<table class="kv">' +
    row("image_ref.sha256（声明）", declaredSha ? '<span class="mono" style="word-break:break-all">'+esc(declaredSha)+'</span>' : '<span class="muted">（缺失）</span>') +
    row("底图实测 SHA-256", '<span class="mono" style="word-break:break-all">'+esc(actualSha)+'</span>') +
    row("image_ref 尺寸（声明）", declaredDimKnown ? (ir.width+"×"+ir.height) : '<span class="muted">（缺失）</span>') +
    row("底图实测尺寸", dimKnown ? (dims.w+"×"+dims.h) : '<span class="muted">尺寸未知（浏览器无法读取）</span>') +
    row("字节比对", shaMatch === null ? '<span class="muted">未比对</span>' : (shaMatch ? '<span style="color:var(--ok)">一致</span>' : '<span style="color:var(--err)">不一致</span>')) +
    row("尺寸比对", dimMatch === null ? '<span class="muted">未比对（尺寸未知 / 声明缺失，不算失配）</span>' : (dimMatch ? '<span style="color:var(--ok)">一致</span>' : '<span style="color:var(--err)">不一致</span>')) +
    '</table>';
  return html;
}

/* ---------- C. SVG 导出预览（本地复刻 export_svg_bytes） ---------- */
var currentSvgText = "";
var currentSvgObjectUrl = null;
var currentSvgFileName = "sif.svg";
function svgXmlEscapeJS(v){
  return String(v === null || v === undefined ? "" : v)
    .replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
    .replace(/"/g,"&quot;").replace(/'/g,"&apos;");
}
function svgCanonNumJS(v){
  var n = Number(v);
  if (!isFinite(n)) return "0";
  if (n === 0) return "0";
  var t = n.toFixed(12);
  while (t.charAt(t.length-1) === "0") t = t.slice(0,-1);
  if (t.charAt(t.length-1) === ".") t = t.slice(0,-1);
  if (t === "-0" || t === "") t = "0";
  return t;
}
function svgArrayOfStringsJS(v){ /* Rust svg_array_of_strings：空格拼接，跳过含空白项 */
  if (!Array.isArray(v)) return "";
  return v.filter(function(x){ return typeof x === "string"; })
          .map(function(x){ return x.trim(); })
          .filter(function(x){ return x && !/\s/.test(x); })
          .join(" ");
}
function compactJsonText(text){ /* 去掉 JSON 字符串外的空白，保留原始数字 lexeme 与键序 */
  var out = "", inStr = false, escFlag = false;
  for (var i=0;i<text.length;i++){
    var ch = text.charAt(i);
    if (inStr){
      out += ch;
      if (escFlag) escFlag = false;
      else if (ch === "\\") escFlag = true;
      else if (ch === '"') inStr = false;
      continue;
    }
    if (ch === '"'){ inStr = true; out += ch; continue; }
    if (/\s/.test(ch)) continue;
    out += ch;
  }
  return out;
}
function rawSemanticJsonText(){
  try {
    if (!currentSifBytes) return "";
    var at = findMagicFromEnd(currentSifBytes);
    if (at < 0) return "";
    var len = readU32BE(currentSifBytes, at+MAGIC_LEN);
    if (!(len >= 0) || at+HEADER_OVERHEAD+len > currentSifBytes.length) return "";
    return new TextDecoder("utf-8").decode(currentSifBytes.subarray(at+HEADER_OVERHEAD, at+HEADER_OVERHEAD+len));
  } catch(e){ return ""; }
}
function collectJsonNumberLexemes(text){ /* 记录路径→原始数字 lexeme，对齐 Rust svg_value_lexeme */
  var map = {}, i = 0;
  function ws(){ while (i<text.length && /\s/.test(text.charAt(i))) i++; }
  function str(){
    var out = ""; i++;
    while (i < text.length){
      var c = text.charAt(i);
      if (c === "\\"){ out += text.slice(i,i+2); i += 2; continue; }
      if (c === '"'){ i++; break; }
      out += c; i++;
    }
    return out;
  }
  function walk(path){
    ws();
    var ch = text.charAt(i);
    if (ch === "{"){
      i++; ws();
      if (text.charAt(i) === "}"){ i++; return; }
      while (i < text.length){
        ws(); var k = str(); ws();
        if (text.charAt(i) === ":") i++;
        walk(path ? path+"."+k : k);
        ws();
        if (text.charAt(i) === ","){ i++; continue; }
        if (text.charAt(i) === "}"){ i++; return; }
        return;
      }
      return;
    }
    if (ch === "["){
      i++; ws();
      var idx = 0;
      if (text.charAt(i) === "]"){ i++; return; }
      while (i < text.length){
        walk(path+"."+idx); idx++; ws();
        if (text.charAt(i) === ","){ i++; continue; }
        if (text.charAt(i) === "]"){ i++; return; }
        return;
      }
      return;
    }
    if (ch === '"'){ str(); return; }
    var start = i;
    while (i < text.length && !/[\s,}\]]/.test(text.charAt(i))) i++;
    var tok = text.slice(start,i);
    if (/^-?(?:\d|\.)/.test(tok) && isFinite(Number(tok))) map[path] = tok;
  }
  try { walk(""); } catch(e){ /* 软降级：lexeme 表为空，回退到 String(number) */ }
  return map;
}
function svgLexemeJS(v, path, lexemes){
  if (!isNum(v)) return null;
  if (Object.prototype.hasOwnProperty.call(lexemes, path) && isFinite(Number(lexemes[path]))) return lexemes[path];
  return String(v);
}
function svgNumJS(v, path, lexemes, problems, label){
  var lex = svgLexemeJS(v, path, lexemes);
  if (lex === null || !isFinite(Number(lex))){ problems.push((label||path)+" 不是合法 JSON number"); return null; }
  return { n:Number(lex), lex:lex };
}
function localIsoSecondsJS(){
  try {
    var d = new Date();
    function p(n){ return (n<10?"0":"")+n; }
    var off = -d.getTimezoneOffset(), sign = off>=0?"+":"-";
    var oh = Math.floor(Math.abs(off)/60), om = Math.abs(off)%60;
    return d.getFullYear()+"-"+p(d.getMonth()+1)+"-"+p(d.getDate())+"T"+
           p(d.getHours())+":"+p(d.getMinutes())+":"+p(d.getSeconds())+sign+p(oh)+":"+p(om);
  } catch(e){ return "浏览器本地时间（运行时生成，读取失败）"; }
}
function buildSvg(s){
  var missingFields = [], skipped = [], problems = [];
  if (!isPlainObject(s)) return { ok:false, missing:["语义层"] };
  if (!isNonemptyStr(s.schema_version)) missingFields.push("schema_version");
  if (!isPlainObject(s.caption)) missingFields.push("caption.short / caption.confidence");
  else {
    if (!isNonemptyStr(s.caption.short)) missingFields.push("caption.short");
    if (!isNum(s.caption.confidence)) missingFields.push("caption.confidence");
  }
  if (!isPlainObject(s.provenance)) missingFields.push("provenance");
  if (!isPlainObject(s.image_ref)) missingFields.push("image_ref");
  if (missingFields.length) return { ok:false, missing:missingFields };
  var lexemes = collectJsonNumberLexemes(rawSemanticJsonText());
  var cap = s.caption, prov = s.provenance, ir = s.image_ref;
  var conf = svgNumJS(cap.confidence, "caption.confidence", lexemes, problems, "caption.confidence");
  var exportedAt = localIsoSecondsJS();
  var payloadSha = "";
  try {
    var payloadText = compactJsonText(rawSemanticJsonText()) || JSON.stringify(s);
    payloadSha = sha256Hex(new TextEncoder().encode(payloadText));
  } catch(e){ payloadSha = ""; }
  var out = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1" data-sif-schema="1"'+
    ' data-schema-version="'+svgXmlEscapeJS(s.schema_version)+'" data-direction="export"'+
    ' data-exported-at="'+svgXmlEscapeJS(exportedAt)+'" data-source-sha256="'+svgXmlEscapeJS(payloadSha)+'"'+
    ' data-embed-image="false">';
  out += "<title>"+svgXmlEscapeJS(cap.short)+"</title>";
  out += '<desc data-confidence="'+svgXmlEscapeJS(conf ? conf.lex : String(cap.confidence))+
         '" data-tags="'+svgXmlEscapeJS(svgArrayOfStringsJS(cap.tags))+'">'+svgXmlEscapeJS(cap.detailed||"")+"</desc>";
  var models = Array.isArray(prov.models) ? prov.models : [], modelParts = [];
  models.forEach(function(m, idx){
    if (!isPlainObject(m)){ problems.push("provenance.models["+idx+"] 非法条目，已跳过"); return; }
    if (!isNonemptyStr(m.name) || !isNonemptyStr(m.version) || !isNonemptyStr(m.task)){
      problems.push("provenance.models["+idx+"] 的 name/version/task 缺失，已跳过"); return;
    }
    var th = svgNumJS(m.confidence_threshold, "provenance.models."+idx+".confidence_threshold", lexemes, problems,
                      "provenance.models["+idx+"].confidence_threshold");
    modelParts.push(m.name+"@"+m.version+":"+m.task+":"+(th ? th.lex : "0"));
  });
  if (!isNonemptyStr(prov.pipeline_name) || !isNonemptyStr(prov.pipeline_version) || !isNonemptyStr(prov.recognition_time))
    problems.push("provenance.pipeline_name / pipeline_version / recognition_time 缺失，metadata 以空值写出");
  out += '<metadata id="provenance" data-pipeline="'+svgXmlEscapeJS(prov.pipeline_name||"")+
         '" data-version="'+svgXmlEscapeJS(prov.pipeline_version||"")+'" data-time="'+svgXmlEscapeJS(prov.recognition_time||"")+
         '" data-models="'+svgXmlEscapeJS(modelParts.join(";"))+'"/>';
  var w = svgNumJS(ir.width, "image_ref.width", lexemes, problems, "image_ref.width");
  var h = svgNumJS(ir.height, "image_ref.height", lexemes, problems, "image_ref.height");
  out += '<rect id="image_ref" x="0" y="0" width="1" height="1" data-format="'+svgXmlEscapeJS(ir.format||"")+
         '" data-width="'+(w?w.lex:"")+'" data-height="'+(h?h.lex:"")+'" data-sha256="'+svgXmlEscapeJS(ir.sha256||"")+'"/>';
  function bboxPath(path){ return path.replace(/\[(\d+)\]/g,".$1"); }
  function appendBBox(obj, path){
    var arr = (isPlainObject(obj.bbox_2d) && Array.isArray(obj.bbox_2d.coords_norm)) ? obj.bbox_2d.coords_norm : null;
    if (!arr || arr.length !== 4){ problems.push(path+" 缺少 4 数 coords_norm，已跳过该条目"); return null; }
    var nums = [];
    for (var k=0;k<4;k++){
      var v = svgNumJS(arr[k], bboxPath(path)+".bbox_2d.coords_norm."+k, lexemes, problems, path+".coords_norm["+k+"]");
      if (!v) return null;
      nums.push(v);
    }
    if (nums.some(function(x){ return x.n<0 || x.n>1; }) || nums[0].n>nums[2].n || nums[1].n>nums[3].n){
      problems.push(path+" bbox_2d 越界或顺序非法，已跳过该条目"); return null;
    }
    return ' x="'+nums[0].lex+'" y="'+nums[1].lex+'" width="'+
           svgCanonNumJS(nums[2].n-nums[0].n)+'" height="'+svgCanonNumJS(nums[3].n-nums[1].n)+'"';
  }
  function appendConfidence(obj, path){
    var c = svgNumJS(obj.confidence, bboxPath(path)+".confidence", lexemes, problems, path+".confidence");
    if (!c || c.n<0 || c.n>1){ problems.push(path+" confidence 缺失或越界，已跳过该条目"); return null; }
    return ' data-confidence="'+svgXmlEscapeJS(c.lex)+'"';
  }
  (Array.isArray(s.objects) ? s.objects : []).forEach(function(o, idx){
    var path = "objects["+idx+"]";
    if (!isPlainObject(o) || !isNonemptyStr(o.id) || !isNonemptyStr(o.category) || o.category === "face"){
      skipped.push(path+(isPlainObject(o) && o.category === "face" ? "（category=face 应放入 faces）" : "（缺 id / category）")); return;
    }
    var cf = appendConfidence(o, path), bb = appendBBox(o, path);
    if (!cf || !bb){ skipped.push(path+"（confidence / bbox 不完整）"); return; }
    out += '<rect id="'+svgXmlEscapeJS(o.id)+'" data-category="'+svgXmlEscapeJS(o.category)+
           '" data-attributes="'+svgXmlEscapeJS(svgArrayOfStringsJS(o.attributes))+'"'+cf+bb+'/>';
  });
  (Array.isArray(s.faces) ? s.faces : []).forEach(function(f, idx){
    var path = "faces["+idx+"]";
    if (!isPlainObject(f) || !isNonemptyStr(f.id)){ skipped.push(path+"（缺 id）"); return; }
    var cf = appendConfidence(f, path), bb = appendBBox(f, path);
    if (!cf || !bb){ skipped.push(path+"（confidence / bbox 不完整）"); return; }
    out += '<rect id="'+svgXmlEscapeJS(f.id)+'" data-category="face" data-attributes="'+
           svgXmlEscapeJS(svgArrayOfStringsJS(f.attributes))+'"'+cf+bb+'/>';
  });
  var texts = (isPlainObject(s.ocr) && Array.isArray(s.ocr.texts)) ? s.ocr.texts : [];
  texts.forEach(function(t, idx){
    var path = "ocr.texts["+idx+"]";
    if (!isPlainObject(t) || !isNonemptyStr(t.content) || !isNonemptyStr(t.language)){
      skipped.push(path+"（缺 content / language）"); return;
    }
    var cf = appendConfidence(t, path), bb = appendBBox(t, path);
    if (!cf || !bb){ skipped.push(path+"（confidence / bbox 不完整）"); return; }
    out += '<text id="ocr'+idx+'" data-language="'+svgXmlEscapeJS(t.language)+'"'+
           (isNonemptyStr(t.id) ? ' data-id="'+svgXmlEscapeJS(t.id)+'"' : "")+cf+bb+'>'+
           svgXmlEscapeJS(t.content)+"</text>";
  });
  var xp = (isPlainObject(s.extensions) && isPlainObject(s.extensions.x_object_parts)) ? s.extensions.x_object_parts : null;
  if (xp) Object.keys(xp).forEach(function(oid){
    if (oid === "_dict_version") return;
    var entry = xp[oid];
    if (!isPlainObject(entry) || !isPlainObject(entry.parts)) return;
    var pairs = [];
    Object.keys(entry.parts).forEach(function(name){
      var pv = entry.parts[name];
      var value = (typeof pv === "string") ? pv : (pv === null ? "null" : "");
      if (!name || !value) return;
      pairs.push(name+"="+value);
    });
    if (!pairs.length) return;
    out += '<metadata id="parts-'+svgXmlEscapeJS(oid)+'" data-category="'+svgXmlEscapeJS(entry.category||"")+
           '" data-parts="'+svgXmlEscapeJS(pairs.join(" "))+'"/>';
  });
  out += "</svg>";
  return { ok:true, text:out, exported_at:exportedAt, skipped:skipped, problems:problems };
}
function renderSvgPanel(s){
  currentSvgText = "";
  var st = $("svgStatus"), box = $("svgSource");
  if (!st || !box) return;
  var res;
  try { res = buildSvg(s); }
  catch(e){
    st.innerHTML = '<div class="fallback">SVG 生成失败（'+esc(e.message||String(e))+'），不影响其他分区</div>';
    box.value = ""; return;
  }
  if (!res.ok){
    st.innerHTML = '<div class="fallback"><strong>无法导出：缺少 '+esc(res.missing.join("、"))+
      '</strong><div class="hint">不抛错、不影响主流程；补齐字段后可点「重新生成 SVG」。</div></div>';
    box.value = ""; return;
  }
  currentSvgText = res.text;
  var name = isNonemptyStr(s.semantic_id) ? s.semantic_id : "sif";
  currentSvgFileName = String(name).replace(/[\\/:*?"<>|]/g,"_")+".svg";
  var notes = "";
  if (res.skipped.length) notes += '<div class="degrade">已跳过 '+res.skipped.length+' 个字段不完整的条目：'+esc(res.skipped.join("；"))+'</div>';
  if (res.problems.length) notes += '<div class="degrade">字段问题（软降级写出）：'+esc(res.problems.join("；"))+'</div>';
  st.innerHTML = '<div class="sync-card sync-ok"><div class="sync-verdict">已生成 SVG 源码（本地复刻 export_svg_bytes，不内嵌底图）</div>'+
    '<div class="hint">导出时间：'+esc(res.exported_at)+'（浏览器本地时间，运行时生成） · data-embed-image="false" · viewBox="0 0 1 1" · 文件名 '+esc(currentSvgFileName)+'</div></div>'+notes;
  box.value = res.text;
  if (currentSvgObjectUrl){ URL.revokeObjectURL(currentSvgObjectUrl); currentSvgObjectUrl = null; }
  $("svgPreviewBox").innerHTML = '<div class="empty">点击「预览 SVG」在本地渲染（Blob URL，无网络请求）</div>';
}
function regenerateSvg(){
  if (!currentSemantic){ showNotice("请先加载一个 .sif 文件"); return; }
  renderSvgPanel(currentSemantic);
  showNotice("SVG 源码已重新生成");
}
function previewSvg(){
  if (!currentSvgText){ showNotice("当前没有可预览的 SVG 源码"); return; }
  try {
    if (currentSvgObjectUrl) URL.revokeObjectURL(currentSvgObjectUrl);
    var blob = new Blob([currentSvgText], { type:"image/svg+xml;charset=utf-8" });
    currentSvgObjectUrl = URL.createObjectURL(blob);
    var box = $("svgPreviewBox");
    box.innerHTML = '<img alt="SVG 本地预览">';
    var img = box.querySelector("img");
    img.onerror = function(){ box.innerHTML = '<div class="fallback">浏览器无法渲染该 SVG（源码仍可复制 / 下载）</div>'; };
    img.src = currentSvgObjectUrl;
  } catch(e){ showNotice("预览失败："+(e.message||String(e))); }
}
function downloadSvg(){
  if (!currentSvgText){ showNotice("当前没有可下载的 SVG 源码"); return; }
  try {
    var blob = new Blob([currentSvgText], { type:"image/svg+xml;charset=utf-8" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url; a.download = currentSvgFileName; document.body.appendChild(a); a.click();
    document.body.removeChild(a); setTimeout(function(){ URL.revokeObjectURL(url); }, 1000);
    showNotice("已下载 "+currentSvgFileName);
  } catch(e){ showNotice("下载失败："+(e.message||String(e))); }
}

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
  $("bboxToggle").addEventListener("change", function(){
    $("bboxLayer").style.display = this.checked ? "block" : "none";
  });
  $("askBtn").addEventListener("click", function(){ runQuestion($("fastQuestion").value); });
  $("fastQuestion").addEventListener("keydown", function(e){ if (e.key === "Enter") runQuestion(this.value); });
  $("copyBtn").addEventListener("click", copyRaw);
  // ---- 图操作面板事件（叠加）----
  renderOpFields();
  Array.prototype.forEach.call($("opTabs").querySelectorAll("button"), function(btn){
    btn.addEventListener("click", function(){
      opActive=btn.getAttribute("data-op");
      Array.prototype.forEach.call($("opTabs").querySelectorAll("button"), function(b){ b.classList.toggle("active", b===btn); });
      renderOpFields();
    });
  });
  $("opApplyBtn").addEventListener("click", runImageOp);
  $("opDownloadBtn").addEventListener("click", downloadOpResult);
  $("opResetBtn").addEventListener("click", resetToOriginal);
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
  // ---- 叠加新能力的事件绑定 ----
  $("demoFullBtn").addEventListener("click", loadDemoFull);
  $("svgGenBtn").addEventListener("click", regenerateSvg);
  $("svgPreviewBtn").addEventListener("click", previewSvg);
  $("svgDownloadBtn").addEventListener("click", downloadSvg);
}
if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", init);
