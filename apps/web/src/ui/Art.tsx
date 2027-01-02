import { useState } from "react";
import acousticDrumKit from "../media/instruments/acoustic_drum_kit.webp";
import acousticGuitar from "../media/instruments/acoustic_guitar.webp";
import altoSaxophoneBrass from "../media/instruments/alto_saxophone_brass.webp";
import analogSynth from "../media/instruments/analog_synth.webp";
import audioInterface from "../media/instruments/audio_interface.webp";
import sslAudioInterface from "../media/instruments/ssl_audio_interface.webp";
import celloOutfit from "../media/instruments/cello_outfit.webp";
import classicalGuitar from "../media/instruments/classical_guitar.webp";
import condenserMicStudio from "../media/instruments/condenser_mic_studio.webp";
import digitalPiano from "../media/instruments/digital_piano.webp";
import electricGuitar from "../media/instruments/electric_guitar.webp";
import electronicDrums from "../media/instruments/electronic_drums.webp";
import guitarHardcaseStand from "../media/instruments/guitar_hardcase_stand.webp";
import guitarPedal from "../media/instruments/guitar_pedal.webp";
import heroAtelier from "../media/instruments/hero_atelier.webp";
import hollowbodyJazzGuitar from "../media/instruments/hollowbody_jazz_guitar.webp";
import instrumentAccessories from "../media/instruments/instrument_accessories.webp";
import jazzBass from "../media/instruments/jazz_bass.webp";
import lesPaulGoldtop from "../media/instruments/les_paul_goldtop.webp";
import midiController from "../media/instruments/midi_controller.webp";
import moogMonosynth from "../media/instruments/moog_monosynth.webp";
import multiEffectsBoard from "../media/instruments/multi_effects_board.webp";
import precisionBassBlack from "../media/instruments/precision_bass_black.webp";
import stagePianoRed from "../media/instruments/stage_piano_red.webp";
import studioHeadphones from "../media/instruments/studio_headphones.webp";
import studioMonitorsPair from "../media/instruments/studio_monitors_pair.webp";
import telecasterButterscotch from "../media/instruments/telecaster_butterscotch.webp";
import tubeGuitarAmp from "../media/instruments/tube_guitar_amp.webp";
import ukuleleKoa from "../media/instruments/ukulele_koa.webp";
import violinOutfit from "../media/instruments/violin_outfit.webp";
import wirelessIemMonitors from "../media/instruments/wireless_iem_monitors.webp";
import acoustic12string from "../media/instruments/acoustic_12string.webp";
import cajonBirchBox from "../media/instruments/cajon_birch_box.webp";
import clarinetEbonySilver from "../media/instruments/clarinet_ebony_silver.webp";
import djControllerDeck from "../media/instruments/dj_controller_deck.webp";
import fluteSilverConcert from "../media/instruments/flute_silver_concert.webp";
import guitarAmpStack from "../media/instruments/guitar_amp_stack.webp";
import handpanSteelDrum from "../media/instruments/handpan_steel_drum.webp";
import pedalboardBoutique from "../media/instruments/pedalboard_boutique.webp";
import ribbonMicVintage from "../media/instruments/ribbon_mic_vintage.webp";
import snareDrumBrass from "../media/instruments/snare_drum_brass.webp";
import trumpetBrassGold from "../media/instruments/trumpet_brass_gold.webp";
import uprightPianoWalnut from "../media/instruments/upright_piano_walnut.webp";
import banjo5string from "../media/instruments/banjo_5string.webp";
import erhuRosewood from "../media/instruments/erhu_rosewood.webp";
import frenchHornBrass from "../media/instruments/french_horn_brass.webp";
import guzhengTraditional from "../media/instruments/guzheng_traditional.webp";
import harpConcertLever from "../media/instruments/harp_concert_lever.webp";
import mandolinSunburst from "../media/instruments/mandolin_sunburst.webp";
import paActiveSpeaker from "../media/instruments/pa_active_speaker.webp";
import pipaChineseLute from "../media/instruments/pipa_chinese_lute.webp";
import tromboneTenorBrass from "../media/instruments/trombone_tenor_brass.webp";
import wirelessMicSystem from "../media/instruments/wireless_mic_system.webp";
import accordionPianoBlack from "../media/instruments/accordion_piano_black.webp";
import harmonicaChromaticSilver from "../media/instruments/harmonica_chromatic_silver.webp";
import bongoCongaPercussion from "../media/instruments/bongo_conga_percussion.webp";
import studioOutboardPreamp from "../media/instruments/studio_outboard_preamp.webp";
import djTurntableDirect from "../media/instruments/dj_turntable_direct.webp";
import doubleBassUpright from "../media/instruments/double_bass_upright.webp";
import diziBambooFlute from "../media/instruments/dizi_bamboo_flute.webp";
import melodicaKeytarSynth from "../media/instruments/melodica_keytar_synth.webp";
import wirelessGuitarSystem from "../media/instruments/wireless_guitar_system.webp";
import acousticFoamBooth from "../media/instruments/acoustic_foam_booth.webp";
import kalimbaThumbPiano from "../media/instruments/kalimba_thumb_piano.webp";
import marimbaXylophoneConcert from "../media/instruments/marimba_xylophone_concert.webp";
import mixingConsoleAnalog from "../media/instruments/mixing_console_analog.webp";
import studioSubwooferMonitor from "../media/instruments/studio_subwoofer_monitor.webp";
import guitarLooperStation from "../media/instruments/guitar_looper_station.webp";
import metronomeMechanicalWood from "../media/instruments/metronome_mechanical_wood.webp";
import celloCarbonCase from "../media/instruments/cello_carbon_case.webp";
import bassUkuleleAcoustic from "../media/instruments/bass_ukulele_acoustic.webp";
import oboeGrenadillaWood from "../media/instruments/oboe_grenadilla_wood.webp";
import bassoonMapleConcert from "../media/instruments/bassoon_maple_concert.webp";
import tubaConcertBrass from "../media/instruments/tuba_concert_brass.webp";
import guqinTraditionalLacquer from "../media/instruments/guqin_traditional_lacquer.webp";
import studioDeskWorkstation from "../media/instruments/studio_desk_workstation.webp";
import micStandBoom from "../media/instruments/mic_stand_boom.webp";
import monitorIsolationStand from "../media/instruments/monitor_isolation_stand.webp";
import vocalEyeballFilter from "../media/instruments/vocal_eyeball_filter.webp";
import xlrMicCable from "../media/instruments/xlr_mic_cable.webp";
import { cx } from "./cx";

export {
  sslAudioInterface,
  acousticDrumKit,
  acousticGuitar,
  altoSaxophoneBrass,
  analogSynth,
  audioInterface,
  celloOutfit,
  classicalGuitar,
  condenserMicStudio,
  digitalPiano,
  electricGuitar,
  electronicDrums,
  guitarHardcaseStand,
  guitarPedal,
  heroAtelier,
  hollowbodyJazzGuitar,
  instrumentAccessories,
  jazzBass,
  lesPaulGoldtop,
  midiController,
  moogMonosynth,
  multiEffectsBoard,
  precisionBassBlack,
  stagePianoRed,
  studioHeadphones,
  studioMonitorsPair,
  telecasterButterscotch,
  tubeGuitarAmp,
  ukuleleKoa,
  violinOutfit,
  wirelessIemMonitors,
  acoustic12string,
  cajonBirchBox,
  clarinetEbonySilver,
  djControllerDeck,
  fluteSilverConcert,
  guitarAmpStack,
  handpanSteelDrum,
  pedalboardBoutique,
  ribbonMicVintage,
  snareDrumBrass,
  trumpetBrassGold,
  uprightPianoWalnut,
  banjo5string,
  erhuRosewood,
  frenchHornBrass,
  guzhengTraditional,
  harpConcertLever,
  mandolinSunburst,
  paActiveSpeaker,
  pipaChineseLute,
  tromboneTenorBrass,
  wirelessMicSystem,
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
  [/IsoAcoustics|ISO-155|隔离减震架|悬浮避震架/i, monitorIsolationStand],
  [/话筒支架|话筒架|麦架|210\/9/i, micStandBoom],
  [/Kaotica|Eyeball/i, vocalEyeballFilter],
  [/\bXLR\b|卡农|话筒线|Canare L-4E6S|Mogami Gold Studio/i, xlrMicCable],
  [/双簧管|Oboe|Lorée|Marigaux|YOB-/i, oboeGrenadillaWood],
  [/大管|巴松|Bassoon|Renard|Schreiber S16/i, bassoonMapleConcert],
  [/大号|上低音号|Tuba|Miraphone|YBB-|EBB534|YEP-/i, tubaConcertBrass],
  [/古琴|伏羲式|仲尼式|蕉叶式|钧天坊|虞山琴社/i, guqinTraditionalLacquer],
  [/工作台|工作桌|音箱脚架|Zaor MIZA|Zaor Croce|Output Platform/i, studioDeskWorkstation],
  [/卡林巴|拇指琴|Kalimba|Hluru|Gecko K17/i, kalimbaThumbPiano],
  [/马林巴|木琴|颤音琴|Marimba|Vibraphone|Adams Soloist|Adams XS2|YM-4600|YV-2700/i, marimbaXylophoneConcert],
  [/调音台|CQ-18T|MG12XU|X32 Producer|BiG SiX|Signature 12/i, mixingConsoleAnalog],
  [/低音炮|低音监听|7050CPM|HS8S|S10\.4|KH 750/i, studioSubwooferMonitor],
  [/循环.*工作站|循环.*单块|Looper|RC-600|RC-500|RC-5|Ditto\+/i, guitarLooperStation],
  [/节拍器|Wittner|SQ200|TM-70T/i, metronomeMechanicalWood],
  [/BAM Newtech|BAM Hightech|GEWA Air|碳纤维.*硬箱|提琴.*硬箱/i, celloCarbonCase],
  [/贝斯尤克里里|U-BASS|M-Bass/i, bassUkuleleAcoustic],
  [/手风琴|Accordion|Hohner Bravo|Scandalli|FR-4x/i, accordionPianoBlack],
  [/口琴|Harmonica|Super 64|Sirius S-64|Marine Band|Seydel/i, harmonicaChromaticSilver],
  [/邦戈|康加|Bongo|Conga|LP Matador|LP Aspire/i, bongoCongaPercussion],
  [/1073SPX|WA-2A|WA76|LA-610|PURE DRIVE|话筒放大器|光电压缩|FET 压缩/i, studioOutboardPreamp],
  [/SL-1200|PLX-1000|AT-LP120|黑胶.*唱盘/i, djTurntableDirect],
  [/低音提琴|Double Bass|SLB300|VB305|SB150/i, doubleBassUpright],
  [/笛子|洞箫|苦竹|紫竹|董雪华|湛文兵/i, diziBambooFlute],
  [/肩背|Keytar|AX-Edge|SHS-500|Vortex Wireless/i, melodicaKeytarSynth],
  [/GLXD16|WL-50|WL-20L|Relay G10|XSW-D|吉他无线/i, wirelessGuitarSystem],
  [/Aston Halo|RF-X|Kaotica|Primacoustic|防反射|吸音板/i, acousticFoamBooth],
  [/古筝|敦煌牌 69|朱雀牌|龙凤牌/i, guzhengTraditional],
  [/琵琶|595D|591D/i, pipaChineseLute],
  [/二胡|虎丘牌|万其兴/i, erhuRosewood],
  [/圆号|YHR-|Hans Hoyer/i, frenchHornBrass],
  [/长号|YSL-|42BO/i, tromboneTenorBrass],
  [/曼陀林|Mandolin|MD515|MD305|F-5G|PM-180/i, mandolinSunburst],
  [/班卓|Banjo|Deering|Gold Tone/i, banjo5string],
  [/竖琴|Harp|Salvi|Lyon & Healy|Ravenna/i, harpConcertLever],
  [/\bPA\b|主扩|有源舞台|K12\.2|DXR12|EON712|ZLX-12/, paActiveSpeaker],
  [/无线.*话筒|无线领夹|SLXD|EW-DX|BLX288|Wireless PRO/i, wirelessMicSystem],
  [/12弦|F-512|562ce|D-12E/i, acoustic12string],
  [/小号|Trumpet|YTR-|180S37|号嘴/i, trumpetBrassGold],
  [/单簧管|Clarinet|R13|YCL-|Backun/i, clarinetEbonySilver],
  [/长笛|Flute|Muramatsu|Sankyo|Miyazawa|YFL-/i, fluteSilverConcert],
  [/立式.*钢琴|CLP-|CA701|LX-6/i, uprightPianoWalnut],
  [/铝带|丝带话筒|Royer|Coles|AEA R84/i, ribbonMicVintage],
  [/DJ|DDJ-|Prime 4|Digitakt|MPC Live/i, djControllerDeck],
  [/箱鼓|卡洪|Cajon|Schlagwerk/i, cajonBirchBox],
  [/军鼓|Black Beauty|SensiTone|Snare/i, snareDrumBrass],
  [/手碟|Handpan|RAV Vast|Amara|D Kurd/i, handpanSteelDrum],
  [/单块板|三联|单块效果器板|Pedal Power|EBS PCF/i, pedalboardBoutique],
  [/箱头|JCM800|Mark VII|Rockerverb|箱体套装/i, guitarAmpStack],
  [/Les Paul|金面|Goldtop/i, lesPaulGoldtop],
  [/Telecaster|Tele/i, telecasterButterscotch],
  [/ES-335|半空心|空心|Gretsch|Casino/i, hollowbodyJazzGuitar],
  [/Precision|StingRay|P-Bass/i, precisionBassBlack],
  [/贝斯|Bass/i, jazzBass],
  [/尤克里里|Ukulele|Kamaka|Kala/i, ukuleleKoa],
  [/古典|尼龙弦|雪松|Cordoba|Alhambra|弗拉门戈/i, classicalGuitar],
  [/电吉他|Stratocaster|SG|PRS|Ibanez|Fender|Gibson/i, electricGuitar],
  [/民谣|原声吉他|单板|Martin|Taylor|LL16/i, acousticGuitar],
  [/Nord|舞台电钢|Stage/i, stagePianoRed],
  [/Moog|Subsequent|Grandmother|波表/i, moogMonosynth],
  [/电钢琴|钢琴|数码钢琴|CP88|FP-|P-225|RD-88|ES920|PX-S|88键/i, digitalPiano],
  [/合成器|Minilogue|Sequential|Prophet|MiniFreak|Prologue|模拟/i, analogSynth],
  [/MIDI|编曲键盘|Launchkey|KeyLab|Arturia|OP-1|控制器/i, midiController],
  [/监听音箱|HS8|8030|A7V|Genelec|ADAM/i, studioMonitorsPair],
  [/电子管|吉他音箱|Twin Reverb|DSL40|AC15|Marshall|VOX/i, tubeGuitarAmp],
  [/综合效果器|Quad Cortex|Helix|HX Stomp|GX-100|效果器板|Pedaltrain/i, multiEffectsBoard],
  [/话筒|麦克风|Neumann|U 87|SM7|C414|Shure SM|电容/i, condenserMicStudio],
  [/入耳|耳返|SE846|IE 400|IEM/i, wirelessIemMonitors],
  [/耳机|耳罩|HD 600|HD 660|DT 1990|Sennheiser|Beyerdynamic|ATH-/i, studioHeadphones],
  [/SSL\s*2|Audient|Zen Quadro|RME|Babyface|UltraLite|Lyra 2/i, sslAudioInterface],
  [/声卡|音频接口|Scarlett|Focusrite|Apollo|Universal Audio|RME|SSL/i, audioInterface],
  [/效果器|混响|延迟|过载|BigSky|Strymon|Boss|Cioks|单块|调音表/i, guitarPedal],
  [/大提琴|Cello|VC200|VC405|SVC-/i, celloOutfit],
  [/萨克斯|长笛|小号|管乐|Selmer|Yanagisawa|YAS-|YTS-|YFL-/i, altoSaxophoneBrass],
  [/小提琴|中提琴|提琴|松香|VL305|V5SC|V7SG|Dominant|弦乐/i, violinOutfit],
  [/原声爵士鼓|爵士鼓|原声鼓|铜镲|镲片|Ludwig|Pearl|TAMA|Zildjian|军鼓/i, acousticDrumKit],
  [/电鼓|鼓棒|电子鼓|TD-|DTX|卡洪|打击/i, electronicDrums],
  [/硬箱|琴箱|琴包|琴架|支架|Gator|MONO|Hercules/i, guitarHardcaseStand],
  [/琴弦|变调夹|调音器|背带|护理油|调湿|配件|Elixir|Addario|Shubb|Boveda|Mogami/i, instrumentAccessories],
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
        "product-art aspect-square shrink-0 bg-[#f4f1eb] object-cover",
        !/\b(size-|w-)/.test(className ?? "") && "w-full",
        rounded,
        className,
      )}
    />
  );
}
