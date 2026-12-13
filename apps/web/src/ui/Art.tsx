import { useState } from "react";
import acousticGuitar from "../media/instruments/acoustic_guitar.webp";
import analogSynth from "../media/instruments/analog_synth.webp";
import audioInterface from "../media/instruments/audio_interface.webp";
import classicalGuitar from "../media/instruments/classical_guitar.webp";
import digitalPiano from "../media/instruments/digital_piano.webp";
import electricGuitar from "../media/instruments/electric_guitar.webp";
import electronicDrums from "../media/instruments/electronic_drums.webp";
import guitarPedal from "../media/instruments/guitar_pedal.webp";
import heroAtelier from "../media/instruments/hero_atelier.webp";
import instrumentAccessories from "../media/instruments/instrument_accessories.webp";
import jazzBass from "../media/instruments/jazz_bass.webp";
import midiController from "../media/instruments/midi_controller.webp";
import studioHeadphones from "../media/instruments/studio_headphones.webp";
import violinOutfit from "../media/instruments/violin_outfit.webp";
import { cx } from "./cx";

export {
  acousticGuitar,
  analogSynth,
  audioInterface,
  classicalGuitar,
  digitalPiano,
  electricGuitar,
  electronicDrums,
  guitarPedal,
  heroAtelier,
  instrumentAccessories,
  jazzBass,
  midiController,
  studioHeadphones,
  violinOutfit,
};

export const range = [
  "监听耳机丝绒替换耳罩",
  "磷铜覆膜民谣吉他琴弦",
  "6.35mm 编织乐器音频线",
  "胡桃木夹式 OLED 调音器",
  "CNC 铝合金精密变调夹",
  "加厚棉麻吉他减压背带",
  "便携折叠实木吉他支架",
  "乐器琴箱恒湿防潮调湿包",
  "奥地利天然小提琴松香",
  "美国山核桃木 5A 专业鼓棒",
  "双层金属网录音防喷罩",
  "天然柠檬吉他指板护理油",
];

export const captions = [
  "开放式/封闭式录音监听耳机替换配件",
  "防锈覆膜磷铜原声吉他琴弦",
  "低电容无氧铜乐器与录音连接线",
  "高精度舞台 OLED 振动调音表",
  "CNC 精密硅胶护颈变调夹",
  "人体工学减压排练背带",
  "实木防刮通用吉他落地支架",
  "双向恒湿单板乐器养护调湿包",
  "低粉尘演奏级天然提琴松香",
  "高密度山核桃木专业打击鼓棒",
  "录音棚人声双层金属防喷滤网",
  "玫瑰木与乌木指板深层护理油",
];

const FALLBACK_RULES: [RegExp, string][] = [
  [/古典|尼龙弦|雪松|Cordoba/i, classicalGuitar],
  [/贝斯|Bass/i, jazzBass],
  [/电吉他|Stratocaster|Telecaster|Fender/i, electricGuitar],
  [/民谣吉他|单板|Martin|D-18|吉他支架/i, acousticGuitar],
  [/电钢琴|钢琴|FP-30|88键/i, digitalPiano],
  [/合成器|Minilogue|KORG|模拟/i, analogSynth],
  [/MIDI|编曲键盘|Launchkey|控制器/i, midiController],
  [/小提琴|提琴|松香|Eastman|弦乐/i, violinOutfit],
  [/电鼓|鼓棒|电子鼓|TD-07|打击/i, electronicDrums],
  [/效果器|混响|延迟|BigSky|Strymon|单块/i, guitarPedal],
  [/耳机|耳罩|HD 600|Sennheiser|监听/i, studioHeadphones],
  [/声卡|音频接口|Scarlett|Focusrite|防喷罩|音频线/i, audioInterface],
  [/琴弦|变调夹|调音器|背带|护理油|调湿|配件|Elixir|Addario/i, instrumentAccessories],
];

export function resolveStudioPhoto(name: string): string {
  for (const [pattern, photo] of FALLBACK_RULES) {
    if (pattern.test(name)) return photo;
  }
  return instrumentAccessories;
}

/** Render uploaded product photo with instant studio photo underlay so initial paint never flashes blank. */
export function Art({
  name,
  src,
  eager = false,
  className,
}: {
  name: string;
  src?: string | null;
  eager?: boolean;
  className?: string;
}) {
  const [failed, setFailed] = useState<string>();
  const rounded = !/rounded-/.test(className ?? "") && "rounded-md";
  const fallback = resolveStudioPhoto(name);
  const primary = src && failed !== src ? src : fallback;

  return (
    <img
      src={primary}
      alt=""
      loading={eager ? "eager" : "lazy"}
      decoding="async"
      style={
        primary !== fallback
          ? { backgroundImage: `url(${fallback})`, backgroundSize: "cover", backgroundPosition: "center" }
          : undefined
      }
      onError={() => {
        if (src && failed !== src) setFailed(src);
      }}
      className={cx(
        "product-art aspect-square w-full bg-[#f5f3ee] object-cover",
        rounded,
        className,
      )}
    />
  );
}
