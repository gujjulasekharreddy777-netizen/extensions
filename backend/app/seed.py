"""Seed ~30 realistic campus items incl. 5 pre-built matching pairs."""
from datetime import datetime, timedelta, timezone
from .models import Item, SessionLocal, Base, engine, AgentLog, Notification, Match, Verification, Handover
from .agents.orchestrator import on_item_created, log

LAT, LNG = 28.6139, 77.2090
def p(dlat, dlng): return (LAT+dlat, LNG+dlng)

# (kind,title,desc,cat,brand,color,marks,secrets,loc,offset,storage,emoji)
ROWS = [
 # --- 5 matched pairs (lost first, then found counterpart later resolves via pipeline) ---
 ("lost","Black Dell laptop","Black Dell laptop lost near library. Sticker on lid, scratch on corner.","laptop","Dell","Black","Sticker on lid, scratch on corner",["space sticker on lid","scratch on bottom right corner","charger cable in side pocket"],"Central Library",p(0.001,0.002),"","💻"),
 ("lost","Blue Samsung phone","Blue Samsung Galaxy phone, cracked screen top corner.","phone","Samsung","Blue","Crack top corner",["cracked screen top right corner","blue star wallpaper","scratch on back camera ring"],"Cafeteria Gate",p(-0.002,0.003),"","📱"),
 ("lost","Brown leather wallet","Brown leather wallet with family photo inside.","wallet","","Brown","Photo inside",["family photo in middle slot","college ID tucked in left flap","Rs 200 cash in zip pocket"],"Bus Stop",p(0.003,-0.002),"","👛"),
 ("lost","White boAt earphones","White boAt earbuds in charging case, earbud L missing tip.","earphones","boAt","White","Case scratch",["white case with small scratch","L earbud missing silicone tip","pairing name BoatBuds-204"],"Sports Complex",p(-0.001,-0.003),"","🎧"),
 ("lost","Red Wildcraft backpack","Red Wildcraft backpack, torn left strap stitching.","bag","Wildcraft","Red","Torn strap stitching",["torn stitching on left strap","blue water bottle in side pocket","name tag inside front pocket"],"Main Gate",p(0.004,0.001),"","🎒"),
 ("found","Dell laptop found","Black Dell laptop found on library desk. Sticker on lid and scratch on corner.","laptop","Dell","Black","Sticker on lid, scratch on corner",["space sticker on lid","scratch on bottom right corner","charger cable in side pocket"],"Central Library Entrance",p(0.0012,0.0022),"Main Security Desk","💻"),
 ("found","Samsung phone found","Blue Samsung phone with crack at top corner, found near cafeteria gate.","phone","Samsung","Blue","Crack top corner",["cracked screen top right corner","blue star wallpaper","scratch on back camera ring"],"Near Cafeteria Gate",p(-0.0018,0.0032),"Main Security Desk","📱"),
 ("found","Brown wallet found","Brown leather wallet found at bus stop shelter, photo inside.","wallet","","Brown","Photo inside",["family photo in middle slot","college ID tucked in left flap","Rs 200 cash in zip pocket"],"Bus Stop Shelter",p(0.0032,-0.0018),"Main Security Desk","👛"),
 ("found","boAt earbuds found","White boAt earbuds case found at sports complex bench.","earphones","boAt","White","Case scratch",["white case with small scratch","L earbud missing silicone tip","pairing name BoatBuds-204"],"Sports Complex Bench",p(-0.0012,-0.0028),"Sports Desk","🎧"),
 ("found","Wildcraft backpack found","Red Wildcraft backpack left at main gate help desk.","bag","Wildcraft","Red","Torn strap stitching",["torn stitching on left strap","blue water bottle in side pocket","name tag inside front pocket"],"Main Gate Help Desk",p(0.0042,0.0012),"Main Security Desk","🎒"),
 # --- singles ---
 ("lost","Student ID card","ID card lost somewhere between hostel and admin block.","id_card","","White","Photo on card",["name Aarav Sharma printed","roll number ending 047","valid till 2027"],"Admin Block Path",p(0.002,-0.004),"","🪪"),
 ("found","Student ID card found","White student ID card found near admin block stairs.","id_card","","White","Photo on card",[],"Admin Block Stairs",p(0.0022,-0.0038),"Admin Office","🪪"),
 ("lost","Steel bottle 1L","Silver steel bottle with dent near base.","bottle","","Silver","Dent near base",["dent near base","black grip band","Coca sticker residue"],"Canteen",p(-0.003,0.001),"","🍶"),
 ("found","Black umbrella","Black umbrella left in Seminar Hall 2.","umbrella","","Black","Red thread on handle",["red thread tied on handle","silver tip"],"Seminar Hall 2",p(0.0005,0.004),"Seminar Hall Desk","☂️"),
 ("lost","Casio watch","Black Casio digital watch, strap slightly loose.","watch","Casio","Black","Loose strap",["black resin strap","digital display scratches"],"Ground Floor Lab",p(-0.004,-0.001),"","⌚"),
 ("found","Physics textbook","HC Verma Concepts of Physics Vol 2 with highlighted page 214.","book","","Orange","Highlighted page",["highlight on page 214","name written inside cover"],"Library Reading Room",p(0.0015,0.0025),"Library Desk","📚"),
 ("lost","Key bunch with red tag","Bunch of 4 keys with red round tag.","keys","","Silver","Red round tag",["red round tag","small bottle opener keychain"],"Hostel Parking",p(0.005,-0.003),"","🔑"),
 ("found","Single key with blue ring","One key with blue plastic ring found at parking.","keys","","Silver","Blue ring",["blue plastic ring"],"Hostel Parking Gate",p(0.0052,-0.0028),"Warden Office","🔑"),
 ("found","Calculator fx-991","Casio fx-991ES calculator found in maths classroom.","calculator","Casio","Black","Scratch on cover",["scratch on slide cover","battery cover taped"],"Maths Classroom 3",p(-0.002,-0.002),"Teacher Desk","🧮"),
 ("lost","HP charger cable","Black HP laptop charger with velcro tie.","charger","HP","Black","Velcro tie",["velcro tie","small burn mark near pin"],"Computer Lab",p(0.0008,-0.0015),"","🔌"),
 ("found","Sony headphones","Black Sony headphones found in auditorium row 12.","earphones","Sony","Black","Foam tear",["foam tear on right cup","Bluetooth name WH-100"],"Auditorium",p(0.006,0.003),"Auditorium Desk","🎧"),
 ("lost","Nike running shoes pair","Blue Nike shoes pair, left lace shorter.","other","Nike","Blue","Short left lace",["left lace shorter than right","mud stain on right heel"],"Sports Ground",p(-0.005,0.004),"","👟"),
 ("found","Reading glasses","Brown frame reading glasses in black case.","glasses","","Brown","Black case",["brown tortoiseshell frame","case has cracked hinge"],"Library Desk 4",p(0.0018,0.0018),"Library Desk","👓"),
 ("lost","Pink water bottle for kids","Pink bottle with cartoon sticker.","bottle","","Pink","Cartoon sticker",["cartoon unicorn sticker","dented lid"],"Playground",p(0.0035,0.005),"","🍶"),
 ("found","Green notebook","Green spiral notebook with name Priya on cover.","book","","Green","Name on cover",["name Priya written on cover","last page has to-do list"],"Classroom B-12",p(-0.001,-0.005),"Classroom Desk","📓"),
 ("found","Wallet black Hansraj","Black wallet found near Hansraj gate... (generic campus gate).","wallet","","Black","Coin zip",["coin zip broken","photo of dog inside"],"North Gate",p(0.006,-0.004),"North Gate Desk","👛"),
 ("lost","iPhone white","White iPhone with yellow case, wallpaper is a beach sunset.","phone","Apple","White","Yellow case",["beach sunset wallpaper","yellow case with crack","scratch near charging port"],"Amphitheatre",p(-0.006,0.002),"","📱"),
 ("found","USB drive 32GB SanDisk","Red SanDisk 32GB pendrive on library counter.","charger","SanDisk","Red","Red body",["red body","files named Thesis_Draft"],"Library Counter",p(0.0011,0.0021),"Library Desk","💾"),
 ("lost","Fossil wallet women","Tan Fossil wallet with coin purse zip.","wallet","Fossil","Brown","Coin zip",["tan leather","coin zip with F charm"],"Cafeteria",p(-0.0025,0.0035),"","👛"),
 ("found","Brown teddy keychain","Small brown teddy keychain found near girls hostel gate.","keys","","Brown","Teddy",["brown teddy with pink bow"],"Girls Hostel Gate",p(0.007,0.001),"Warden Office","🧸"),
]

def seed(force=False):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(Item).count() and not force:
            print(f"DB already has {db.query(Item).count()} items — pass force/reset to reseed"); return
        for m in (Handover, Verification, Match, AgentLog, Notification):
            db.query(m).delete()
        db.query(Item).delete(); db.commit()
        base = datetime.now(timezone.utc)
        items = []
        for i, (kind,title,desc,cat,brand,color,marks,secrets,loc,(la,ln),storage,emoji) in enumerate(ROWS):
            it = Item(kind=kind, title=title, description=desc, category=cat, brand=brand, color=color,
                      distinctive_marks=marks, secret_details=secrets, location_name=loc, lat=la, lng=ln,
                      storage_location=storage, reporter_name="Seed User", reporter_email=f"seed{i%5}@campus.edu",
                      reporter_phone="9876500000", consent=1, image_note=emoji,
                      created_at=base - timedelta(hours=(30-i)))
            db.add(it); items.append(it)
        db.commit()
        for it in items:
            db.refresh(it); on_item_created(db, it)
        # one already-returned pair (boAt earbuds) so stats/charts show a real recovery
        from .models import Match as _M, Handover as _H
        from .agents.orchestrator import recovery as _rec
        bl = db.query(Item).filter(Item.kind=="lost", Item.title.contains("boAt")).first()
        bf = db.query(Item).filter(Item.kind=="found", Item.title.contains("boAt")).first()
        bm = db.query(_M).filter(_M.lost_id==bl.id, _M.found_id==bf.id).first() if bl and bf else None
        if bm:
            bm.status = "RETURNED"; bl.status = "RETURNED"; bf.status = "RETURNED"
            db.add(_H(match_id=bm.id, pickup_point="Main Security Desk", slot="Yesterday 4–6 PM",
                      code=_rec.make_code(bm.id), status="RETURNED"))
            log(db, "RecoveryAgent", "seed_returned", "boAt earbuds returned at Main Security Desk (seed example)", bl.id, bm.id)
            db.commit()
        print(f"Seeded {len(items)} items (30). Pairs: laptop, phone, wallet, earbuds, backpack + ID card.")
    finally:
        db.close()

if __name__ == "__main__":
    seed(force=True)
