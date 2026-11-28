"""DART v8 -> Autodesk Fusion 360
Ausfuehren: Utilities > Add-Ins > Skripte und Zusatzmodule > "+" > diesen Ordner waehlen > Ausfuehren.
Legt ein neues Design an und importiert jede STEP-Datei aus ../../step als eigene Komponente.
Die Teile liegen schon in Einbaulage (Nase unten bei Z=0, Einheit mm), daher werden keine Transformationen gesetzt.
Druckteile -> Komponente "Druckteile", Kaufteile (ref_*) -> Komponente "Kaufteile (Referenz)", hell und halbtransparent.
"""
import os, traceback
import adsk.core, adsk.fusion

NAMEN = {
    '01_nase_mit_stange': '01 Nase mit Stange', '02_elektronik_bucht': '02 Elektronik-Bucht',
    '03_elektronik_schlitten': '03 Elektronik-Schlitten', '04_heck_finnen_kern': '04 Heck mit Finnen und Kern',
    '05_sicherungskeil_ausloeseservo': '05 Sicherungskeil Ausloese-Servo', '06_ausloese_scheibe': '06 Ausloese-Scheibe',
    '07_schirmhaube': '07 Schirmhaube', '08_ballon_kupplung': '08 Ballon-Kupplung',
    '09_passungstest_verzahnung': '09 Passungstest Verzahnung (nicht verbaut)',
}

def step_ordner():
    hier = os.path.dirname(os.path.realpath(__file__))
    for kandidat in (os.path.join(hier, '..', '..', 'step'), os.path.join(hier, '..', 'step'), os.path.join(hier, 'step')):
        if os.path.isdir(kandidat):
            return os.path.normpath(kandidat)
    return None

def neue_komponente(parent, name):
    occ = parent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    occ.component.name = name
    return occ

def importiere(app, datei, ziel_comp, name):
    im = app.importManager
    opts = im.createSTEPImportOptions(datei)
    opts.isViewFit = False
    vorher = ziel_comp.occurrences.count
    if hasattr(im, 'importToTarget2'):
        im.importToTarget2(opts, ziel_comp)
    else:
        im.importToTarget(opts, ziel_comp)
    neu = [ziel_comp.occurrences.item(i) for i in range(vorher, ziel_comp.occurrences.count)]
    for occ in neu:
        occ.component.name = name
    return neu

def hell_machen(app, design, occ):
    try:
        occ.opacity = 0.45
    except Exception:
        pass
    try:
        lib = app.materialLibraries.itemByName('Fusion Appearance Library') or app.materialLibraries.itemByName('Fusion 360 Appearance Library')
        vorlage = None
        for n in ('Plastic - Matte (White)', 'Paint - Enamel Glossy (White)', 'Plastic - Glossy (White)'):
            vorlage = lib.appearances.itemByName(n) if lib else None
            if vorlage: break
        if vorlage:
            ap = design.appearances.itemByName(vorlage.name) or design.appearances.addByCopy(vorlage, vorlage.name)
            occ.appearance = ap
    except Exception:
        pass

def run(context):
    app = adsk.core.Application.get()
    ui = app.userInterface
    try:
        ordner = step_ordner()
        if not ordner:
            dlg = ui.createFolderDialog(); dlg.title = 'Ordner mit den DART-STEP-Dateien waehlen'
            if dlg.showDialog() != adsk.core.DialogResults.DialogOK:
                return
            ordner = dlg.folder
        dateien = sorted(f for f in os.listdir(ordner) if f.lower().endswith(('.step', '.stp')))
        if not dateien:
            ui.messageBox('Keine STEP-Dateien gefunden in:\n' + ordner); return
        app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(app.activeProduct)
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType
        design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        root = design.rootComponent
        root.name = 'DART v8 Drop'
        druck = neue_komponente(root, 'Druckteile')
        kauf = neue_komponente(root, 'Kaufteile (Referenz)')
        fehler = []
        for f in dateien:
            stamm = os.path.splitext(f)[0]
            ziel = kauf if stamm.startswith('ref_') else druck
            name = NAMEN.get(stamm, stamm.replace('ref_', 'Kaufteil ').replace('_', ' '))
            try:
                neu = importiere(app, os.path.join(ordner, f), ziel.component, name)
                if stamm.startswith('ref_'):
                    for occ in neu: hell_machen(app, design, occ)
                if stamm.startswith('09_'):
                    for occ in neu: occ.isLightBulbOn = False
            except Exception:
                fehler.append(f)
            adsk.doEvents()
        app.activeViewport.fit()
        text = f'{len(dateien) - len(fehler)} von {len(dateien)} Teilen importiert.'
        if fehler:
            text += '\nFehler bei: ' + ', '.join(fehler)
        ui.messageBox(text, 'DART v8 Import')
    except Exception:
        ui.messageBox('Fehler:\n' + traceback.format_exc())
