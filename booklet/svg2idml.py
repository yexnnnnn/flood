"""Convert the booklet's simple SVG figures into InDesign 2021 IDML files whose
lines, shapes and text are native InDesign objects (stroke weight, colour and
text all editable). Raster parts (hillshade) stay as linked PNGs.

  python3 svg2idml.py  ->  out_vec/<name>.idml + out_vec/Links/
1 SVG unit = 1 pt, except the satellite overlay (1024 px image) which is drawn at 0.75 pt/px.
"""
import os, re, base64, zipfile, struct, json, xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out_vec'); LNK = os.path.join(OUT, 'Links'); os.makedirs(LNK, exist_ok=True)
SVGNS = '{http://www.w3.org/2000/svg}'; XL = '{http://www.w3.org/1999/xlink}href'
HDR = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
NS = 'xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="16.0"'
X = lambda s: escape(s, {'"': '&quot;'})

def parse_d(d):
    """M/L/H/V/Z (absolute) -> list of (points, closed)."""
    subs, cur, x, y = [], None, 0.0, 0.0
    for cmd, args in re.findall(r'([MLHVZmlhvz])([^MLHVZmlhvz]*)', d):
        n = [float(v) for v in re.findall(r'-?\d*\.?\d+(?:e-?\d+)?', args)]
        if cmd == 'M':
            cur = [[], False]; subs.append(cur)
            for i in range(0, len(n), 2): x, y = n[i], n[i + 1]; cur[0].append((x, y))
        elif cmd == 'L':
            for i in range(0, len(n), 2): x, y = n[i], n[i + 1]; cur[0].append((x, y))
        elif cmd == 'H':
            for v in n: x = v; cur[0].append((x, y))
        elif cmd == 'V':
            for v in n: y = v; cur[0].append((x, y))
        elif cmd in 'Zz': cur[1] = True
        else: raise ValueError('relative path command ' + cmd)
    return [(p, c) for p, c in subs if len(p) >= 2]

def clip_closed(pts, r):
    x0, y0, x1, y1 = r
    for inside, inter in [
        (lambda p: p[0] >= x0, lambda a, b: (x0, a[1] + (b[1] - a[1]) * (x0 - a[0]) / (b[0] - a[0]))),
        (lambda p: p[0] <= x1, lambda a, b: (x1, a[1] + (b[1] - a[1]) * (x1 - a[0]) / (b[0] - a[0]))),
        (lambda p: p[1] >= y0, lambda a, b: (a[0] + (b[0] - a[0]) * (y0 - a[1]) / (b[1] - a[1]), y0)),
        (lambda p: p[1] <= y1, lambda a, b: (a[0] + (b[0] - a[0]) * (y1 - a[1]) / (b[1] - a[1]), y1))]:
        if not pts: break
        o = []
        for i, b in enumerate(pts):
            a = pts[i - 1]
            if inside(b):
                if not inside(a): o.append(inter(a, b))
                o.append(b)
            elif inside(a): o.append(inter(a, b))
        pts = o
    return pts

def clip_open(pts, r):
    """Liang-Barsky per segment; returns list of polylines."""
    x0, y0, x1, y1 = r; out, cur = [], []
    for a, b in zip(pts, pts[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]; t0, t1, ok = 0.0, 1.0, True
        for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
            if p == 0:
                if q < 0: ok = False; break
            else:
                t = q / p
                if p < 0: t0 = max(t0, t)
                else: t1 = min(t1, t)
        if not ok or t0 > t1:
            if len(cur) > 1: out.append(cur)
            cur = []; continue
        A = (a[0] + t0 * dx, a[1] + t0 * dy); B = (a[0] + t1 * dx, a[1] + t1 * dy)
        if not cur or cur[-1] != A:
            if len(cur) > 1: out.append(cur)
            cur = [A]
        cur.append(B)
        if t1 < 1:
            out.append(cur); cur = []
    if len(cur) > 1: out.append(cur)
    return out

def hexcol(v):
    if not v or v == 'none': return None
    v = v.strip()
    if v.startswith('#'):
        v = v[1:]
        if len(v) == 3: v = ''.join(c * 2 for c in v)
        return v.upper()
    return {'white': 'FFFFFF', 'black': '000000'}.get(v)

def txt_width(t, size):
    return sum(size if ord(c) > 0x2E7F else size * .62 for c in t)

class Doc:
    def __init__(self, name, W, H, scale=1.0):
        self.name, self.W, self.H, self.s = name, W * scale, H * scale, scale
        self.items = {'base': [], 'art': []}; self.stories = []; self.colors = {}; self.uid = 0; self.fonts = set()
    def nid(self, p): self.uid += 1; return f'{p}{self.uid}'
    def col(self, h):
        if h is None: return 'Swatch/None'
        if h == 'FFFFFF': return 'Color/Paper'
        self.colors[h] = 1; return f'Color/{h}'
    def P(self, x, y): return (round(x * self.s, 3), round(y * self.s - self.H / 2, 3))   # page sits at x=0, y=-H/2
    def geom(self, subs):
        g = ''
        for pts, closed in subs:
            g += f'<GeometryPathType PathOpen="{"false" if closed else "true"}"><PathPointArray>'
            for x, y in pts:
                X_, Y_ = self.P(x, y); g += f'<PathPointType Anchor="{X_} {Y_}" LeftDirection="{X_} {Y_}" RightDirection="{X_} {Y_}"/>'
            g += '</PathPointArray></GeometryPathType>'
        return f'<Properties><PathGeometry>{g}</PathGeometry></Properties>'
    def transp(self, st):
        o, fo, so = st['opacity'], st['fill-opacity'], st['stroke-opacity']
        t = ''
        if o < 1: t += f'<TransparencySetting><BlendingSetting Opacity="{round(o * 100, 1)}"/></TransparencySetting>'
        if so < 1: t += f'<StrokeTransparencySetting><BlendingSetting Opacity="{round(so * 100, 1)}"/></StrokeTransparencySetting>'
        if fo < 1: t += f'<FillTransparencySetting><BlendingSetting Opacity="{round(fo * 100, 1)}"/></FillTransparencySetting>'
        return t
    def stroke_attrs(self, st):
        sc = hexcol(st['stroke']); sw = st['stroke-width'] * self.s if sc else 0
        cap = {'round': 'RoundEndCap', 'square': 'ProjectingEndCap'}.get(st['stroke-linecap'], 'ButtEndCap')
        join = {'round': 'RoundEndJoin', 'bevel': 'BevelEndJoin'}.get(st['stroke-linejoin'], 'MiterEndJoin')
        dash = ' StrokeType="StrokeStyle/$ID/Dashed"' if st['stroke-dasharray'] not in ('', 'none') else ''
        return f'StrokeColor="{self.col(sc)}" StrokeWeight="{round(sw, 3)}" EndCap="{cap}" EndJoin="{join}"{dash}'
    def shape(self, tag, subs, st, layer='art', name=''):
        fc = hexcol(st['fill']); nm = f' Name="{X(name)}"' if name else ''
        self.items[layer].append(f'<{tag} Self="{self.nid("p")}"{nm} ContentType="Unassigned" FillColor="{self.col(fc)}" {self.stroke_attrs(st)} '
                                 f'ItemTransform="1 0 0 1 0 0" AppliedObjectStyle="ObjectStyle/$ID/[None]">{self.geom(subs)}{self.transp(st)}</{tag}>')
    def oval(self, cx, cy, r, st):
        k = .5523 * r; pts = [(cx - r, cy), (cx, cy - r), (cx + r, cy), (cx, cy + r)]
        hand = [((0, k), (0, -k)), ((-k, 0), (k, 0)), ((0, -k), (0, k)), ((k, 0), (-k, 0))]
        g = '<GeometryPathType PathOpen="false"><PathPointArray>'
        for (x, y), ((lx, ly), (rx, ry)) in zip(pts, hand):
            A, L, R = self.P(x, y), self.P(x + lx, y + ly), self.P(x + rx, y + ry)
            g += f'<PathPointType Anchor="{A[0]} {A[1]}" LeftDirection="{L[0]} {L[1]}" RightDirection="{R[0]} {R[1]}"/>'
        g += '</PathPointArray></GeometryPathType>'
        fc = hexcol(st['fill'])
        self.items['art'].append(f'<Oval Self="{self.nid("o")}" ContentType="Unassigned" FillColor="{self.col(fc)}" {self.stroke_attrs(st)} '
                                 f'ItemTransform="1 0 0 1 0 0" AppliedObjectStyle="ObjectStyle/$ID/[None]"><Properties><PathGeometry>{g}</PathGeometry></Properties>{self.transp(st)}</Oval>')
    def image(self, x, y, w, h, fname, clip=None):
        gw, gh = struct.unpack('>II', open(os.path.join(LNK, fname), 'rb').read(24)[16:24])
        fx0, fy0, fx1, fy1 = x, y, x + w, y + h
        if clip: fx0, fy0, fx1, fy1 = max(fx0, clip[0]), max(fy0, clip[1]), min(fx1, clip[2]), min(fy1, clip[3])
        ox, oy = self.P(x, y); sx, sy = w * self.s / gw, h * self.s / gh
        self.items['base'].append(
            f'<Rectangle Self="{self.nid("r")}" Name="{X(fname)}" ContentType="GraphicType" FillColor="Swatch/None" StrokeColor="Swatch/None" StrokeWeight="0" ItemTransform="1 0 0 1 0 0" AppliedObjectStyle="ObjectStyle/$ID/[Normal Graphics Frame]">'
            f'{self.geom([([(fx0, fy0), (fx0, fy1), (fx1, fy1), (fx1, fy0)], True)])}'
            f'<Image Self="{self.nid("g")}" ItemTransform="{sx:.6f} 0 0 {sy:.6f} {ox} {oy}"><Properties><GraphicBounds Left="0" Top="0" Right="{gw}" Bottom="{gh}"/></Properties>'
            f'<Link Self="{self.nid("l")}" LinkResourceURI="file:Links/{fname}" LinkResourceFormat="$ID/Portable Network Graphics (PNG)" StoredState="Normal" LinkClassID="35906" LinkClientID="257" LinkResourceModified="false" LinkObjectModified="false" ShowInUI="true" CanEmbed="true" CanUnembed="true" CanPackage="true" ImportPolicy="NoAutoImport" ExportPolicy="NoAutoExport"/>'
            f'</Image></Rectangle>')
    def empty_frame(self, name):
        self.items['base'].append(f'<Rectangle Self="{self.nid("r")}" Name="{X(name)}" ContentType="GraphicType" FillColor="Swatch/None" StrokeColor="Swatch/None" StrokeWeight="0" ItemTransform="1 0 0 1 0 0" AppliedObjectStyle="ObjectStyle/$ID/[Normal Graphics Frame]">'
                                  f'{self.geom([([(0, 0), (0, self.H / self.s), (self.W / self.s, self.H / self.s), (self.W / self.s, 0)], True)])}<FrameFittingOption FittingOnEmptyFrame="FillProportionally"/></Rectangle>')
    def text(self, x, y, t, st, halo=None):
        size = st['font-size']; fam = st['font-family'].split(',')[0].strip().strip('\'"')
        bold = str(st['font-weight']) in ('bold', '600', '700', '800', '900'); style = 'Bold' if bold else 'Regular'
        self.fonts.add((fam, style))
        anchor = st['text-anchor']; w = txt_width(t, size) * 1.25 + 8
        x0 = {'start': x, 'middle': x - w / 2, 'end': x - w}[anchor]
        just = {'start': '', 'middle': ' Justification="CenterAlign"', 'end': ' Justification="RightAlign"'}[anchor]
        top = y - size * .93
        for hl in ([halo] if halo else []) + [None]:
            sid = self.nid('st'); fc = hexcol(st['fill'])
            sattr = (f' StrokeColor="{self.col(hl[0])}" StrokeWeight="{round(hl[1] * self.s, 2)}"' if hl else '')
            fill = self.col(hl[0]) if hl else self.col(fc)
            body = (f'<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/$ID/NormalParagraphStyle"{just}>'
                    f'<CharacterStyleRange AppliedCharacterStyle="CharacterStyle/$ID/[No character style]" FontStyle="{style}" PointSize="{round(size * self.s, 2)}" FillColor="{fill}"{sattr}>'
                    f'<Properties><AppliedFont type="string">{X(fam)}</AppliedFont><Leading type="unit">{round(size * self.s * 1.2, 2)}</Leading></Properties><Content>{X(t)}</Content></CharacterStyleRange></ParagraphStyleRange>')
            self.stories.append((sid, HDR + f'<idPkg:Story {NS}><Story Self="{sid}" AppliedTOCStyle="n" UserText="true" IsEndnoteStory="false" TrackChanges="false" StoryTitle="$ID/" AppliedNamedGrid="n">'
                                 '<StoryPreference OpticalMarginAlignment="false" OpticalMarginSize="12" FrameType="TextFrameType" StoryOrientation="Horizontal" StoryDirection="LeftToRightDirection"/>'
                                 f'<InCopyExportOption IncludeGraphicProxies="true" IncludeAllResources="false"/>{body}</Story></idPkg:Story>'))
            self.items['art'].append(f'<TextFrame Self="{self.nid("tf")}" ParentStory="{sid}" PreviousTextFrame="n" NextTextFrame="n" ContentType="TextType" ItemTransform="1 0 0 1 0 0" AppliedObjectStyle="ObjectStyle/$ID/[Normal Text Frame]">'
                                     f'{self.geom([([(x0, top), (x0, top + size * 1.6), (x0 + w, top + size * 1.6), (x0 + w, top)], True)])}'
                                     '<TextFramePreference TextColumnCount="1" AutoSizingType="Off" VerticalJustification="TopAlign" FirstBaselineOffset="AscentOffset" InsetSpacing="0 0 0 0"/></TextFrame>')

    def write(self):
        W, H = self.W, self.H
        page = (f'<Page Self="pg1" Name="1" AppliedTrapPreset="TrapPreset/$ID/kDefaultTrapStyleName" AppliedMaster="n" OverrideList="" TabOrder="" GridStartingPoint="TopOutside" UseMasterGrid="true" '
                f'GeometricBounds="0 0 {H} {W}" ItemTransform="1 0 0 1 0 {-H / 2}" MasterPageTransform="1 0 0 1 0 0"><Properties><PageColor type="enumeration">UseMasterColor</PageColor></Properties>'
                f'<MarginPreference ColumnCount="1" ColumnGutter="12" Top="0" Bottom="0" Left="0" Right="0" ColumnDirection="Horizontal" ColumnsPositions="0 {W}"/></Page>')
        items = ''.join(i.replace('<Rectangle ', '<Rectangle ItemLayer="uBase" ', 1) if i.startswith('<Rectangle') else re.sub(r'^<(\w+) ', r'<\1 ItemLayer="uBase" ', i) for i in self.items['base']) + \
                ''.join(re.sub(r'^<(\w+) ', r'<\1 ItemLayer="uArt" ', i) for i in self.items['art'])
        spread = HDR + f'<idPkg:Spread {NS}><Spread Self="sp1" PageCount="1" BindingLocation="0" AllowPageShuffle="true" ShowMasterItems="true" PageTransitionType="None" FlattenerOverride="Default" ItemTransform="1 0 0 1 0 0">{page}{items}</Spread></idPkg:Spread>'
        cols = ''.join(f'<Color Self="Color/{h}" Model="Process" Space="RGB" ColorValue="{int(h[0:2], 16)} {int(h[2:4], 16)} {int(h[4:6], 16)}" ColorOverride="Normal" AlternateSpace="NoAlternateColor" AlternateColorValue="" Name="#{h}" ColorEditable="true" ColorRemovable="true" Visible="true" SwatchCreatorID="7937"/>' for h in self.colors)
        graphic = (HDR + f'<idPkg:Graphic {NS}>'
                   '<Color Self="Color/Black" Model="Process" Space="CMYK" ColorValue="0 0 0 100" ColorOverride="Specialblack" AlternateSpace="NoAlternateColor" AlternateColorValue="" Name="Black" ColorEditable="false" ColorRemovable="false" Visible="true" SwatchCreatorID="7937"/>'
                   '<Color Self="Color/Paper" Model="Process" Space="CMYK" ColorValue="0 0 0 0" ColorOverride="Specialpaper" AlternateSpace="NoAlternateColor" AlternateColorValue="" Name="Paper" ColorEditable="true" ColorRemovable="false" Visible="true" SwatchCreatorID="7937"/>'
                   '<Color Self="Color/Registration" Model="Registration" Space="CMYK" ColorValue="100 100 100 100" ColorOverride="Specialregistration" AlternateSpace="NoAlternateColor" AlternateColorValue="" Name="Registration" ColorEditable="false" ColorRemovable="false" Visible="true" SwatchCreatorID="7937"/>'
                   + cols +
                   '<Ink Self="Ink/$ID/Process Cyan" Name="$ID/Process Cyan" Angle="75" ConvertToProcess="false" Frequency="70" NeutralDensity="0.61" PrintInk="true" TrapOrder="1" InkType="Normal"/>'
                   '<Ink Self="Ink/$ID/Process Magenta" Name="$ID/Process Magenta" Angle="15" ConvertToProcess="false" Frequency="70" NeutralDensity="0.76" PrintInk="true" TrapOrder="2" InkType="Normal"/>'
                   '<Ink Self="Ink/$ID/Process Yellow" Name="$ID/Process Yellow" Angle="0" ConvertToProcess="false" Frequency="70" NeutralDensity="0.16" PrintInk="true" TrapOrder="3" InkType="Normal"/>'
                   '<Ink Self="Ink/$ID/Process Black" Name="$ID/Process Black" Angle="45" ConvertToProcess="false" Frequency="70" NeutralDensity="1.7" PrintInk="true" TrapOrder="4" InkType="Normal"/>'
                   '<Swatch Self="Swatch/None" Name="None" ColorEditable="false" ColorRemovable="false" Visible="true" SwatchCreatorID="7937"/>'
                   '<StrokeStyle Self="StrokeStyle/$ID/Solid" Name="$ID/Solid"/><StrokeStyle Self="StrokeStyle/$ID/Dashed" Name="$ID/Dashed"/>'
                   '</idPkg:Graphic>')
        fams = {}
        for f, s in self.fonts: fams.setdefault(f, set()).add(s)
        fonts = HDR + f'<idPkg:Fonts {NS}>' + ''.join(
            f'<FontFamily Self="di{i}" Name="{X(f)}">' + ''.join(f'<Font Self="di{i}Font{j}" FontFamily="{X(f)}" Name="{X(f)} {s}" PostScriptName="$ID/" Status="Installed" FontStyleName="{s}" FontType="OpenTypeTT" WritingScript="0" FullName="{X(f)} {s}" FullNameNative="{X(f)} {s}" FontStyleNameNative="{s}" PlatformName="$ID/" Version=""/>' for j, s in enumerate(sorted(ss))) + '</FontFamily>'
            for i, (f, ss) in enumerate(fams.items())) + '</idPkg:Fonts>'
        styles = (HDR + f'<idPkg:Styles {NS}>'
                  '<RootCharacterStyleGroup Self="u79"><CharacterStyle Self="CharacterStyle/$ID/[No character style]" Imported="false" SplitDocument="false" EmitCss="true" StyleUniqueId="$ID/" IncludeClass="true" Name="$ID/[No character style]"/></RootCharacterStyleGroup>'
                  '<RootParagraphStyleGroup Self="u78"><ParagraphStyle Self="ParagraphStyle/$ID/[No paragraph style]" Name="$ID/[No paragraph style]" Imported="false" FontStyle="Regular" PointSize="12"><Properties><AppliedFont type="string">Noto Sans SC</AppliedFont></Properties></ParagraphStyle>'
                  '<ParagraphStyle Self="ParagraphStyle/$ID/NormalParagraphStyle" Name="$ID/NormalParagraphStyle" Imported="false" NextStyle="ParagraphStyle/$ID/NormalParagraphStyle" KeyboardShortcut="0 0" Hyphenation="false"><Properties><BasedOn type="string">$ID/[No paragraph style]</BasedOn><PreviewColor type="enumeration">Nothing</PreviewColor></Properties></ParagraphStyle></RootParagraphStyleGroup>'
                  '<RootCellStyleGroup Self="u8b"><CellStyle Self="CellStyle/$ID/[None]" AppliedParagraphStyle="ParagraphStyle/$ID/[No paragraph style]" Name="$ID/[None]"/></RootCellStyleGroup>'
                  '<RootTableStyleGroup Self="u8d"><TableStyle Self="TableStyle/$ID/[No table style]" Name="$ID/[No table style]"/><TableStyle Self="TableStyle/$ID/[Basic Table]" Name="$ID/[Basic Table]"/></RootTableStyleGroup>'
                  '<RootObjectStyleGroup Self="u95"><ObjectStyle Self="ObjectStyle/$ID/[None]" Name="$ID/[None]"/><ObjectStyle Self="ObjectStyle/$ID/[Normal Graphics Frame]" Name="$ID/[Normal Graphics Frame]"/>'
                  '<ObjectStyle Self="ObjectStyle/$ID/[Normal Text Frame]" Name="$ID/[Normal Text Frame]"/><ObjectStyle Self="ObjectStyle/$ID/[Normal Grid]" Name="$ID/[Normal Grid]"/></RootObjectStyleGroup>'
                  '</idPkg:Styles>')
        prefs = (HDR + f'<idPkg:Preferences {NS}>'
                 f'<DocumentPreference PageHeight="{H}" PageWidth="{W}" PagesPerDocument="1" FacingPages="false" DocumentBleedTopOffset="0" DocumentBleedBottomOffset="0" DocumentBleedInsideOrLeftOffset="0" DocumentBleedOutsideOrRightOffset="0" DocumentBleedUniformSize="true" '
                 'SlugTopOffset="0" SlugBottomOffset="0" SlugInsideOrLeftOffset="0" SlugRightOrOutsideOffset="0" DocumentSlugUniformSize="false" PreserveLayoutWhenShuffling="true" AllowPageShuffle="true" OverprintBlack="true" PageBinding="LeftToRight" ColumnDirection="Horizontal" ColumnGuideLocked="true" MasterTextFrame="false" SnippetImportUsesOriginalLocation="false" Intent="PrintIntent" StartPageNumber="1"/>'
                 f'<MarginPreference ColumnCount="1" ColumnGutter="12" Top="0" Bottom="0" Left="0" Right="0" ColumnDirection="Horizontal" ColumnsPositions="0 {W}"/>'
                 '<ViewPreference HorizontalMeasurementUnits="Millimeters" VerticalMeasurementUnits="Millimeters" LineMeasurementUnits="Points" TextSizeMeasurementUnits="Points" TypographicMeasurementUnits="Points" PrintDialogMeasurementUnits="Millimeters" CursorKeyIncrement="0.25" GuideSnaptoZone="4" ShowFrameEdges="true" ShowRulers="true"/>'
                 '</idPkg:Preferences>')
        layer = lambda i, n, c, lock: f'<Layer Self="{i}" Name="{n}" Visible="true" Locked="{lock}" IgnoreWrap="false" ShowGuides="true" LockGuides="false" UI="true" Expendable="true" Printable="true"><Properties><LayerColor type="enumeration">{c}</LayerColor></Properties></Layer>'
        designmap = (HDR + '<?aid style="50" type="document" readerVersion="6.0" featureSet="257" product="16.0(55)" ?>\n'
                     f'<Document xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="16.0" Self="d" StoryList="{" ".join(s for s, _ in self.stories)}" ZeroPoint="0 0" ActiveLayer="uArt" '
                     'CMYKProfile="Coated FOGRA39 (ISO 12647-2:2004)" RGBProfile="sRGB IEC61966-2.1" SolidColorIntent="UseColorSettings" AfterBlendingIntent="UseColorSettings" DefaultImageIntent="UseColorSettings" '
                     'RGBPolicy="PreserveEmbeddedProfiles" CMYKPolicy="CombinationOfPreserveAndSafeCmyk" AccurateLABSpots="false">'
                     '<Language Self="Language/$ID/English%3a USA" Name="$ID/English: USA" SingleQuotes="&#x2018;&#x2019;" DoubleQuotes="&#x201c;&#x201d;" PrimaryLanguageName="$ID/English" SublanguageName="$ID/USA" Id="269" HyphenationVendor="Hunspell" SpellingVendor="Hunspell"/>'
                     '<idPkg:Graphic src="Resources/Graphic.xml"/><idPkg:Fonts src="Resources/Fonts.xml"/><idPkg:Styles src="Resources/Styles.xml"/><idPkg:Preferences src="Resources/Preferences.xml"/>'
                     + layer('uArt', '线条文字', 'Red', 'false') + layer('uBase', '底图', 'LightBlue', 'false') +
                     '<idPkg:Spread src="Spreads/Spread_sp1.xml"/>'
                     '<Section Self="sec1" Length="1" Name="" ContinueNumbering="false" IncludeSectionPrefix="false" PageNumberStyle="Arabic" PageStart="pg1" SectionPrefix="" PageNumberStart="1" Marker="" AlternateLayoutLength="1" AlternateLayout="Letter V"/>'
                     + ''.join(f'<idPkg:Story src="Stories/Story_{s}.xml"/>' for s, _ in self.stories) + '</Document>')
        container = HDR + '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="designmap.xml" media-type="text/xml"/></rootfiles></container>'
        p = os.path.join(OUT, self.name + '.idml')
        with zipfile.ZipFile(p, 'w') as z:
            z.writestr(zipfile.ZipInfo('mimetype'), 'application/vnd.adobe.indesign-idml-package', compress_type=zipfile.ZIP_STORED)
            for n, d in [('META-INF/container.xml', container), ('designmap.xml', designmap), ('Resources/Graphic.xml', graphic), ('Resources/Fonts.xml', fonts),
                         ('Resources/Styles.xml', styles), ('Resources/Preferences.xml', prefs), ('Spreads/Spread_sp1.xml', spread)] + [(f'Stories/Story_{a}.xml', b) for a, b in self.stories]:
                z.writestr(n, d.encode('utf-8'), compress_type=zipfile.ZIP_DEFLATED)
        return p

INH = ('fill', 'stroke', 'stroke-width', 'stroke-linecap', 'stroke-linejoin', 'stroke-dasharray', 'font-family', 'font-size', 'font-weight', 'text-anchor')
def style_of(el, parent):
    st = {k: parent[k] for k in INH}; st.update({'opacity': 1.0, 'fill-opacity': parent['fill-opacity'], 'stroke-opacity': parent['stroke-opacity']})
    for k in INH:
        if el.get(k) is not None: st[k] = el.get(k)
    for k in ('opacity', 'fill-opacity', 'stroke-opacity'):
        if el.get(k) is not None: st[k] = float(el.get(k)) * (st[k] if k != 'opacity' else 1)
    st['stroke-width'] = float(st['stroke-width']); st['font-size'] = float(st['font-size'])
    return st

def convert(svg_path, name, scale=1.0, frame_name=None):
    root = ET.parse(svg_path).getroot()
    vb = [float(v) for v in (root.get('viewBox') or f'0 0 {root.get("width")} {root.get("height")}').split()]
    doc = Doc(name, vb[2], vb[3], scale)
    if frame_name: doc.empty_frame(frame_name)
    clips = {c.get('id'): c for c in root.iter(SVGNS + 'clipPath')}
    base_st = {'fill': '#000', 'stroke': 'none', 'stroke-width': '1', 'stroke-linecap': 'butt', 'stroke-linejoin': 'miter', 'stroke-dasharray': '',
               'font-family': 'Noto Sans SC', 'font-size': '10', 'font-weight': '400', 'text-anchor': 'start', 'fill-opacity': 1.0, 'stroke-opacity': 1.0}
    imgn = [0]; first_bg = [True]
    def walk(el, st, tx, ty, clip):
        tag = el.tag.replace(SVGNS, '')
        if tag in ('clipPath', 'defs'): return
        st = style_of(el, st) if tag != 'svg' else style_of(el, base_st)
        if st['opacity'] < 1 and tag in ('g',): st['fill-opacity'] *= st['opacity']; st['stroke-opacity'] *= st['opacity']; st['opacity'] = 1.0
        m = re.match(r'translate\(\s*(-?[\d.]+)[\s,]+(-?[\d.]+)\s*\)', el.get('transform') or '')
        if el.get('transform') and not m: raise ValueError('unsupported transform ' + el.get('transform'))
        if m: tx, ty = tx + float(m.group(1)), ty + float(m.group(2))
        cp = re.match(r'url\(#(.+)\)', el.get('clip-path') or '')
        if cp:
            r = clips[cp.group(1)].find(SVGNS + 'rect'); rx, ry = float(r.get('x', 0)) + tx, float(r.get('y', 0)) + ty
            clip = (rx, ry, rx + float(r.get('width')), ry + float(r.get('height')))
        T = lambda pts: [(x + tx, y + ty) for x, y in pts]
        def emit(subs, closedfill=True):
            out = []
            for pts, closed in subs:
                pts = T(pts)
                if clip:
                    if closed: pts = clip_closed(pts, clip); out += [(pts, True)] if len(pts) > 2 else []
                    else: out += [(p, False) for p in clip_open(pts, clip)]
                else: out.append((pts, closed))
            return out
        if tag == 'path':
            subs = emit(parse_d(el.get('d')))
            if subs: doc.shape('Polygon', subs, st)
        elif tag == 'polyline' or tag == 'polygon':
            n = [float(v) for v in re.findall(r'-?\d*\.?\d+', el.get('points'))]
            subs = emit([(list(zip(n[0::2], n[1::2])), tag == 'polygon')])
            if subs: doc.shape('Polygon', subs, st)
        elif tag == 'line':
            subs = emit([([(float(el.get('x1', 0)), float(el.get('y1', 0))), (float(el.get('x2', 0)), float(el.get('y2', 0)))], False)])
            if subs: doc.shape('GraphicLine', subs, st)
        elif tag == 'rect':
            x, y, w, h = (float(el.get(k, 0)) for k in ('x', 'y', 'width', 'height'))
            pts = [(x, y), (x, y + h), (x + w, y + h), (x + w, y)]
            full = x == 0 and y == 0 and w >= vb[2] and h >= vb[3]
            subs = emit([(pts, True)])
            if subs: doc.shape('Rectangle', subs, st, layer='base' if full else 'art', name='背景' if full else '')
        elif tag == 'circle':
            doc.oval(float(el.get('cx', 0)) + tx, float(el.get('cy', 0)) + ty, float(el.get('r')), st)
        elif tag == 'text':
            t = ''.join(el.itertext())
            halo = (hexcol(el.get('stroke')), float(el.get('stroke-width', 2))) if el.get('paint-order') == 'stroke' else None
            if halo: st = dict(st, stroke='none')
            if clip and not (clip[0] <= float(el.get('x', 0)) + tx <= clip[2] and clip[1] <= float(el.get('y', 0)) + ty <= clip[3]): return
            doc.text(float(el.get('x', 0)) + tx, float(el.get('y', 0)) + ty, t, st, halo)
        elif tag == 'image':
            href = el.get('href') or el.get(XL)
            imgn[0] += 1; fname = f'{name}_{imgn[0]}.png'
            open(os.path.join(LNK, fname), 'wb').write(base64.b64decode(href.split(',', 1)[1]))
            x, y = float(el.get('x', 0)) + tx, float(el.get('y', 0)) + ty
            doc.image(x, y, float(el.get('width')), float(el.get('height')), fname, clip)
        for c in el: walk(c, st, tx, ty, clip)
    walk(root, base_st, 0, 0, (0, 0, vb[2], vb[3]))
    return doc.write()

if __name__ == '__main__':
    jobs = [('satellite/routes_overlay.svg', 'satellite_routes', .75, '卫星图（把 ArcGIS 截图放进这个框）'),
            ('gis/map_route.svg', 'map_route', 1, None), ('gis/profile.svg', 'profile', 1, None),
            ('gis/ridgeline.svg', 'ridgeline', 1, None), ('gis/section.svg', 'section', 1, None)]
    for src, nm, sc, fr in jobs:
        print(convert(os.path.join(HERE, src), nm, sc, fr))
