// 小Lin说 · 重理 | 六片选帧 | 2026-12-16
// 按工作台正式编号查找静态设计参数。空字段供换稿使用，原片和动效分别管理。
// 窗口、遮挡、文字与安全区按实际项目核对。原片比例不限定交付画幅。
(function (root) {
 const DEFAULT_PARAMS = /*__PARAMS_START__*/{
  "11": {
    "selection": "A02",
    "group": "开场章节",
    "label": "地平线章节页",
    "layout": "上方主副标题，中间水平光带，下方双人剪影",
    "slots": {
      "title": "",
      "subtitle": "",
      "horizonAsset": null,
      "subjectAsset": null
    }
  },
  "12": {
    "selection": "A03",
    "group": "开场章节",
    "label": "数字叠品牌卡",
    "layout": "照片压暗，数字从卡片后方露出，讲解位在下",
    "slots": {
      "backdrop": null,
      "brand": "",
      "brandAsset": null,
      "value": null,
      "unit": "",
      "presenter": null
    }
  },
  "13": {
    "selection": "A05",
    "group": "开场章节",
    "label": "金属标题与品牌墙",
    "layout": "主标题居中，次标题收小，背景照片降亮。竖屏重排标题与人物",
    "slots": {
      "title": "",
      "subtitle": "",
      "backdrop": null,
      "logos": [],
      "person": null
    }
  },
  "14": {
    "selection": "B01",
    "group": "口播叠加",
    "label": "指尖数字卡",
    "layout": "小卡贴近指尖，亮色数字居上，释义居下，避开人脸",
    "slots": {
      "value": null,
      "unit": "",
      "caption": "",
      "side": "left",
      "anchor": "gesture"
    }
  },
  "15": {
    "selection": "B02",
    "group": "口播叠加",
    "label": "双侧人物剪影",
    "layout": "左右肩分别放一人，高低错开，两张脸让出中间的主讲人",
    "slots": {
      "leftCutout": null,
      "rightCutout": null,
      "higherSide": "left"
    }
  },
  "16": {
    "selection": "B06",
    "group": "口播叠加",
    "label": "环绕关键词",
    "layout": "关键词沿头肩外缘展开，中央留给主讲人，主次用明度区分",
    "slots": {
      "terms": [
        {
          "label": null,
          "weight": null
        },
        {
          "label": null,
          "weight": null
        },
        {
          "label": null,
          "weight": null
        },
        {
          "label": null,
          "weight": null
        },
        {
          "label": null,
          "weight": null
        },
        {
          "label": null,
          "weight": null
        },
        {
          "label": null,
          "weight": null
        }
      ],
      "avoidFace": true
    }
  },
  "17": {
    "selection": "C03",
    "group": "逻辑图解",
    "label": "一项拆三路",
    "layout": "顶部为总项，下面三条色带分流，子项归到对应分支，右侧留边",
    "slots": {
      "heading": "",
      "subject": null,
      "branches": [
        {
          "label": "",
          "icon": null,
          "items": []
        },
        {
          "label": "",
          "icon": null,
          "items": []
        },
        {
          "label": "",
          "icon": null,
          "items": []
        }
      ]
    }
  },
  "18": {
    "selection": "D01",
    "group": "数据算账",
    "label": "三项费用拆分",
    "layout": "实物与金额并排展示，分项在上，各自连到实物，当前项单独提亮",
    "slots": {
      "subject": null,
      "total": null,
      "unit": "",
      "parts": [
        {
          "label": null,
          "amount": null,
          "icon": null
        },
        {
          "label": null,
          "amount": null,
          "icon": null
        },
        {
          "label": null,
          "amount": null,
          "icon": null
        }
      ],
      "activeParts": []
    }
  },
  "19": {
    "selection": "D02",
    "group": "数据算账",
    "label": "双柱差价",
    "layout": "两列共用基线，两个数值同级排版，斜面指示高度差",
    "slots": {
      "subject": null,
      "unit": "",
      "columns": [
        {
          "label": null,
          "amount": null
        },
        {
          "label": null,
          "amount": null
        }
      ],
      "baseline": 0,
      "showDifference": true
    }
  },
  "20": {
    "selection": "D04",
    "group": "数据算账",
    "label": "透视榜单",
    "layout": "场地照片压暗，前景榜单轻微倾斜，暂未揭晓的行用问号",
    "slots": {
      "heading": "",
      "backdrop": null,
      "rows": [
        {
          "name": null,
          "portrait": null,
          "amount": null
        },
        {
          "name": null,
          "portrait": null,
          "amount": null
        },
        {
          "name": null,
          "portrait": null,
          "amount": null
        },
        {
          "name": null,
          "portrait": null,
          "amount": null
        },
        {
          "name": null,
          "portrait": null,
          "amount": null
        },
        {
          "name": null,
          "portrait": null,
          "amount": null
        },
        {
          "name": null,
          "portrait": null,
          "amount": null
        },
        {
          "name": null,
          "portrait": null,
          "amount": null
        },
        {
          "name": null,
          "portrait": null,
          "amount": null
        },
        {
          "name": null,
          "portrait": null,
          "amount": null
        }
      ],
      "unit": "",
      "hiddenRanks": [
        1,
        2,
        3
      ]
    }
  },
  "21": {
    "selection": "E03",
    "group": "新闻文件",
    "label": "暗底署名摘引",
    "layout": "背景压暗，来源、摘引和日期分三层，明确标注重排摘录",
    "slots": {
      "sourceName": "",
      "sourceUrl": "",
      "date": "",
      "quote": "",
      "background": null,
      "displayLabel": "重排摘录"
    }
  },
  "22": {
    "selection": "F02",
    "group": "人物地图",
    "label": "身份与数值并列",
    "layout": "左边竖卡承接破框人像，右侧放大数字，单位退后",
    "slots": {
      "name": "",
      "role": "",
      "portrait": null,
      "metric": "",
      "value": null,
      "unit": ""
    }
  },
  "23": {
    "selection": "G01",
    "group": "小窗构图",
    "label": "左人右表",
    "layout": "讲解人在左侧窄竖卡，右侧为透视表，保持横向间隙",
    "slots": {
      "presenter": null,
      "columns": [],
      "rows": [],
      "windowShape": "roundedVertical",
      "windowPosition": "left"
    }
  },
  "24": {
    "selection": "G02",
    "group": "小窗构图",
    "label": "回到讲解人",
    "layout": "保留并压暗底图，讲解人转到中间，旁边可显示暂停符号",
    "slots": {
      "presenter": null,
      "backdrop": null,
      "pauseIcon": null,
      "windowPosition": "center"
    }
  },
  "25": {
    "selection": "G03",
    "group": "小窗构图",
    "label": "上人下物",
    "layout": "主讲人在上，实物放在双色分界，下方给价格留空间",
    "slots": {
      "presenter": null,
      "product": null,
      "windowPosition": "topCenter",
      "windowShape": "circle",
      "labels": []
    }
  },
  "26": {
    "selection": "G04",
    "group": "小窗构图",
    "label": "榜单上角圆窗",
    "layout": "圆窗和标题共用首行，数据行完整保留，右侧金额对齐",
    "slots": {
      "presenter": null,
      "title": "",
      "rows": [
        {
          "portrait": null,
          "name": null,
          "amount": null
        },
        {
          "portrait": null,
          "name": null,
          "amount": null
        },
        {
          "portrait": null,
          "name": null,
          "amount": null
        },
        {
          "portrait": null,
          "name": null,
          "amount": null
        },
        {
          "portrait": null,
          "name": null,
          "amount": null
        }
      ],
      "unit": "",
      "windowPosition": "topRight",
      "windowShape": "circle"
    }
  },
  "27": {
    "selection": "G05",
    "group": "小窗构图",
    "label": "下方独立讲解位",
    "layout": "右边人物卡，左边数值，讲解人放下方居中空位",
    "slots": {
      "presenter": null,
      "name": "",
      "personAsset": null,
      "metric": "",
      "value": null,
      "unit": "",
      "windowPosition": "bottomCenter",
      "windowShape": "circle"
    }
  },
  "28": {
    "selection": "H01",
    "group": "灵感池",
    "label": "人群中突出一人",
    "layout": "同类卡片重复铺底并压暗，前景只放大一张人物卡",
    "slots": {
      "backgroundCards": [],
      "foreground": {
        "name": "",
        "role": "",
        "portrait": null
      }
    }
  },
  "29": {
    "selection": "H02",
    "group": "灵感池",
    "label": "抽屉揭晓答案",
    "layout": "深色背景，立体抽屉中间放答案，浅色烟雾包围关键词",
    "slots": {
      "header": "",
      "keyword": "",
      "drawerAsset": null,
      "revealAsset": null
    }
  }
}/*__PARAMS_END__*/;
 const registry = root.XiaolinRethinkFrameParams || (root.XiaolinRethinkFrameParams = {});
 Object.assign(registry, DEFAULT_PARAMS);
})(globalThis);
