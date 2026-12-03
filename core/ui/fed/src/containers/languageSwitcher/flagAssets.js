import { ReactComponent as FlagBr } from './flags/br.svg';
import { ReactComponent as FlagCn } from './flags/cn.svg';
import { ReactComponent as FlagDe } from './flags/de.svg';
import { ReactComponent as FlagEs } from './flags/es.svg';
import { ReactComponent as FlagFr } from './flags/fr.svg';
import { ReactComponent as FlagGb } from './flags/gb.svg';
import { ReactComponent as FlagId } from './flags/id.svg';
import { ReactComponent as FlagIn } from './flags/in.svg';
import { ReactComponent as FlagIt } from './flags/it.svg';
import { ReactComponent as FlagJp } from './flags/jp.svg';
import { ReactComponent as FlagKr } from './flags/kr.svg';
import { ReactComponent as FlagNl } from './flags/nl.svg';
import { ReactComponent as FlagPl } from './flags/pl.svg';
import { ReactComponent as FlagPt } from './flags/pt.svg';
import { ReactComponent as FlagRu } from './flags/ru.svg';
import { ReactComponent as FlagSe } from './flags/se.svg';
import { ReactComponent as FlagTr } from './flags/tr.svg';
import { ReactComponent as FlagUs } from './flags/us.svg';

/** API `flag`（ISO）→ 内联 React SVG（进 JS bundle，无额外 HTTP）。 */
export const FLAG_COMPONENT_BY_CODE = {
  br: FlagBr,
  cn: FlagCn,
  de: FlagDe,
  es: FlagEs,
  fr: FlagFr,
  gb: FlagGb,
  id: FlagId,
  in: FlagIn,
  it: FlagIt,
  jp: FlagJp,
  kr: FlagKr,
  nl: FlagNl,
  pl: FlagPl,
  pt: FlagPt,
  ru: FlagRu,
  se: FlagSe,
  tr: FlagTr,
  us: FlagUs,
};

export function flagComponent(code) {
  const key = String(code || '').trim().toLowerCase();
  return FLAG_COMPONENT_BY_CODE[key] || null;
}
