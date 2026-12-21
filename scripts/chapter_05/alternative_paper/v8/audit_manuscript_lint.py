#!/usr/bin/env python3
"""Editorial and reproducibility lint for the single-source FCDS manuscript."""
import argparse, re, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[4]
TEX=ROOT/'chapters/05_conclusion_future_work/alternative_paper/publication_fcds/main_fcds.tex'
BIB=ROOT/'chapters/05_conclusion_future_work/alternative_paper/publication_fcds/refs_fcds.bib'

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--venue',required=True); ap.add_argument('--tex',type=Path,default=TEX); args=ap.parse_args()
    s=args.tex.read_text(encoding='utf8'); b=BIB.read_text(encoding='utf8'); issues=[]
    def require(ok,msg):
        print(('PASS ' if ok else 'FAIL ')+msg)
        if not ok: issues.append(msg)
    patterns={
      'internal version/stage labels':r'\b(?:V[345]|WP-A2|Stage\s+D2|G[0-5])\b',
      'overclaim language':r'\b(?:first|no prior|out-of-domain|exact restricted DRO)\b',
      'unresolved citation/style placeholders':r'\[(?:VERIFY_BIB|FETCH_FCDS_STY)\]',
    }
    for name,pat in patterns.items(): require(not re.search(pat,s,re.I),name+' absent')
    require('\u2013' not in s and '\u2014' not in s,'no Unicode dash characters substituted into source')
    require('\\PoolCov=100' in s and 'not the unweighted mean of daily coverage' in s,'pooled coverage definition distinguished from daily mean')
    require('symmetric-difference churn is $2s_t$' in s,'swap count and symmetric-difference churn are distinguished')
    require('$c$ is swaps per hour' in s and '$\\Bsw$ is swaps per day' in s and '$\\Tcomp$ is elapsed solver time in seconds' in s and '$\\gopt$ is a solver certificate statistic' in s,'B_sw, c, T_comp, and g_opt units/types separated')
    require('Alt text:' in s and 'grayscale marker patterns' in s.lower(),'figure includes explicit alt text and grayscale/pattern caption')
    require(not re.search(r'\\texttt\{[^}]{22,}\}',s),'no long unbreakable texttt strings')
    require('\\usepackage{fcds}' in s and (TEX.parent/'fcds.sty').is_file(),'official local FCDS style is referenced and present')
    require('\\address{' in s and '\\begin{keywords}' in s and 'Funding' in s and 'Conflict of Interest' in s and 'Author Contributions' in s and 'Data and Code Availability' in s,'required frontmatter and declarations present')
    require('Exploratory / Post-hoc' in s,'risk branch evidence tier explicit')
    require('does not imply NP-hardness' in s and 'does not imply np-hardness' in s.lower(),'non-TU and LP gap are not presented as hardness proof')
    require('they are not revenue, causal utility, or unmet demand' in s and 'revenue uplift' not in s.lower(),'reward-proxy limits are explicit; no positive causal/revenue claim')
    keys=set(re.findall(r'\\cite\{([^}]+)\}',s)); bibkeys=set(re.findall(r'@\w+\s*\{\s*([^,\s]+)',b))
    used={k.strip() for group in keys for k in group.split(',')}
    missing=sorted(used-bibkeys)
    require(not missing,'all citation keys resolve in refs_fcds.bib'+(f': {missing}' if missing else ''))
    require(not re.search(r'\[VERIFY_BIB\]|\[FETCH_FCDS_STY\]',b),'bibliography/style placeholders absent')
    print(f'\nSUMMARY checks={15} failures={len(issues)}')
    return bool(issues)
if __name__=='__main__': raise SystemExit(main())
