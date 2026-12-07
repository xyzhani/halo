"""Phrase bank for gen_leads.py v2.

Template syntax: "{a|b|c}" picks one option (flat, no nesting). An empty option
("{|very }") means "nothing". Every template under a trade+urgency key must keep
that urgency's cue in EVERY expansion, so labels stay correct whatever is picked:
  emergency = active damage / safety risk right now
  soon      = real problem, can wait a day or a few days
  flexible  = quote, upgrade, maintenance, "sometime"
"""

TRADES = ["appliance_repair", "chimney", "cleaning", "electrical", "fencing", "garage_doors",
          "hvac", "landscaping", "locksmith", "painting", "pest_control", "plumbing",
          "pool_spa", "roofing", "water_damage", "window_glass"]

PROBLEMS = {
 "plumbing": {
  "emergency": [
   "a pipe {burst|split|blew} under the {kitchen|bathroom} sink and water is {spraying|gushing|pouring} {everywhere|all over the floor}",
   "the basement is {flooding|filling with water} {from the water heater|from a burst pipe|and it's still coming in}",
   "sewage is {backing up|coming up} {into the shower|through the floor drain|into the tub} and {it smells awful|it won't stop}",
   "the toilet {is overflowing|keeps overflowing} and {won't stop|the shutoff valve is stuck}, water is {going everywhere|soaking the floor}",
   "{the water heater|our hot water tank} {is leaking|burst} and {there's water spreading across the garage|the utility room is flooding}",
   "water is {pouring|leaking} {through the kitchen ceiling|out of the wall} from a {pipe upstairs|broken pipe} {right now|as I type this}",
   "a frozen pipe {burst|cracked} {in the crawlspace|in the garage wall} and water is {running|gushing} {nonstop|out fast}",
  ],
  "soon": [
   "the {bathroom|kitchen} sink {drains really slowly|takes forever to drain|is backing up a little}",
   "the toilet {keeps running|runs} {all night|every few minutes|constantly}",
   "there's a {small|slow} {drip|leak} under the {kitchen|bathroom} sink{| that we've been catching in a bowl}",
   "the shower {has barely any pressure|only gets lukewarm|drips nonstop when it's off}",
   "the {garbage disposal|dishwasher drain} is {clogged|jammed} and the sink won't drain",
   "the water heater is {making popping noises|running out of hot water fast|taking ages to heat}",
   "{the|our} {kitchen faucet|bathroom tap} {won't shut off all the way|is loose and wobbly|keeps dripping}",
  ],
  "flexible": [
   "we want a quote to {replace|upgrade} our {old water heater|water heater to a tankless one}",
   "looking to {install|put in} a new {kitchen faucet|bathroom vanity|toilet} {sometime next month|when you have time|this spring}",
   "we'd like the {outdoor spigot|washer hookup} moved {before spring|sometime this year|whenever}",
   "{thinking about|planning} a {bathroom remodel|kitchen remodel} and need {a plumber's quote|plumbing quoted} {later this year|in a couple of months|eventually}",
   "{can you|could someone} quote {a water softener install|a whole-house water filter} {sometime|for next month|for us}",
   "we want {a sewer camera inspection|our drains checked} {before we buy a house|as maintenance}, no rush",
  ]},
 "hvac": {
  "emergency": [
   "the {furnace|heater} {died|quit|stopped working} and it's {below freezing|9 degrees|so cold} outside, the house is at {48|45|50} degrees",
   "no heat at all {tonight|right now} and we have a {newborn|baby|toddler} at home",
   "the AC {quit|died|stopped} in {a heat wave|this 104 degree heat} and my {elderly mom|grandpa|dad with heart problems} lives with us",
   "the {furnace|boiler} is {making a burning smell|smoking} and {the house smells like something is melting|there's smoke coming from the vents}",
   "the {boiler|furnace} {cut out|shut down} {overnight|this morning} and {the pipes might freeze|it's freezing in here}, {no heat at all|zero heat}",
  ],
  "soon": [
   "the AC is running but {blowing warm-ish air|not cooling much|barely cold}",
   "the furnace {makes a loud banging noise|bangs and rattles|clunks} when it starts",
   "one {upstairs|back} room {never gets warm|is always way colder than the rest}",
   "the {thermostat|heat pump} {keeps shutting off|short cycles every few minutes|won't hold the temperature}",
   "there's {water pooling|a puddle} under the {AC unit|indoor unit|furnace} {in the basement|in the closet}",
   "the {outdoor AC unit|condenser} is {humming but the fan won't spin|making a grinding noise}",
   "the {boiler|furnace} {keeps losing pressure|needs resetting every day} but it still runs",
  ],
  "flexible": [
   "we want our {yearly|annual|fall} {furnace|AC|boiler} {tune-up|service|maintenance} booked",
   "looking for a quote on a {new heat pump|new AC system|new furnace}",
   "thinking about adding a {mini split|ductless unit} to the {garage|sunroom|attic room} {next month|this year|eventually}",
   "{could you|can you} quote {duct cleaning|a smart thermostat install|new ductwork} {sometime|when convenient|for later}",
   "we're {comparing quotes|getting estimates} to replace our {20 year old|aging|old} {AC|furnace} {before summer|before winter|next year}",
  ]},
 "roofing": {
  "emergency": [
   "water is {pouring|dripping fast|coming} through the {bedroom|living room|kitchen} ceiling {during this storm|right now with all this rain}",
   "a {tree branch|big limb} {punched|smashed} a hole in the roof and {it's raining in|rain is getting in}",
   "{part of|a section of} the roof {blew off|peeled back} in the wind and {rain is coming into the attic|the attic is getting soaked}",
   "the ceiling is {sagging|bulging} with water {from a roof leak|under the roof} and {it's still raining|looks like it might come down}",
   "{the storm|hail} {tore up|ripped up} the roof and {water is leaking into the house|we have buckets everywhere}{| right now}",
  ],
  "soon": [
   "a few shingles {blew off|came loose} in the wind {last night|yesterday}",
   "there's a {water stain|brown stain} {spreading|getting bigger} on the {ceiling|upstairs ceiling}",
   "the gutter is {pulling away|coming loose} from the roof",
   "{the flashing around the chimney|a vent boot} looks {cracked|loose} and {we see a little drip when it rains|it leaks a bit in heavy rain}",
   "we found {granules|bits of shingle} in the gutters and {a spot that looks bare|some curling shingles}",
   "{a skylight|the skylight} {drips a little|leaks slightly} when it rains hard",
  ],
  "flexible": [
   "we need a quote for a {full roof replacement|new roof} {this summer|next year|sometime}",
   "want someone to inspect the roof {before we sell the house|before we buy|as a check-up}",
   "{interested in|looking at} {a metal roof|new gutters|gutter guards} {for next season|eventually|and want a quote}",
   "{could you|can you} {quote|price out} {cleaning the moss off the roof|a roof tune-up} {sometime|when you can|this fall}",
  ]},
 "electrical": {
  "emergency": [
   "an outlet in the {kitchen|bedroom|living room} is {sparking|arcing} and {smells like burning plastic|there's a burning smell}",
   "half the house lost power and the breaker panel is {hot to the touch|buzzing loudly|smoking a little}",
   "{a light switch|a wall plate} is {smoking|melted and warm} and {I can smell something burning|it smells hot}",
   "a {power line|service wire} {is down in our yard|got pulled off the house in the storm} and {it's sparking|sparks are coming off it}",
   "{the|our} {panel|fuse box} {made a loud pop|went bang} and {now there's a burning smell|smoke came out}",
  ],
  "soon": [
   "one outlet in the {living room|bathroom|garage} {stopped working|is dead}",
   "the lights flicker {whenever the dryer runs|when the AC kicks on|in the evening}",
   "a breaker keeps tripping in the {bathroom|kitchen|basement}",
   "{the|a} {GFCI outlet|bathroom outlet} won't reset{| no matter what I try}",
   "{the ceiling fan|a light fixture} {stopped working|hums} and {the bulbs are fine|it's not the switch}",
   "{a few|some} outlets in the {bedroom|office} {feel warm|are loose and plugs fall out}",
  ],
  "flexible": [
   "we want an EV charger {installed|put in} in the garage",
   "looking for a quote to add {recessed lights|under-cabinet lighting|outdoor lighting}",
   "want to upgrade the {panel|electrical panel} {sometime this spring|later this year|eventually}",
   "{can you|could you} quote {a whole-home generator hookup|wiring for a hot tub|new outlets in the basement} {sometime|for next month|when you can}",
   "{thinking about|planning} {smart switches|a ceiling fan install} {throughout the house|in two rooms}, no rush",
  ]},
 "pest_control": {
  "emergency": [
   "there's a {wasp|hornet} swarm inside the {kids' bedroom|living room|kitchen}",
   "bees are {pouring|coming} out of a wall into the {living room|nursery|hallway}",
   "{yellow jackets|wasps} {are swarming|got inside} and my {son|daughter|husband} {is allergic|got stung and is allergic}",
   "{a hornet nest|a wasp nest} fell {by the back door|onto the porch} and {they're swarming|they're everywhere} {inside and out|and getting in the house}",
  ],
  "soon": [
   "we hear {mice|rats|something scratching} in the walls at night",
   "seeing {lots of|a trail of} ants in the {kitchen|bathroom}",
   "found {droppings|mouse droppings} in the {pantry|cupboards|garage}",
   "{we keep seeing|there are} {cockroaches|roaches} in the kitchen {at night|when we turn the lights on}",
   "{a wasp nest|a hornet nest} is {growing|building up} {under the eaves|by the front door}, outside for now",
   "{bed bugs|something} {bit us|is biting us} {at night|in bed} and we found {small blood spots|little bugs}",
  ],
  "flexible": [
   "want a {quarterly|yearly} pest plan quote",
   "looking for a termite inspection {before buying a house|for our closing|as a check}",
   "{could you|can you} {quote|set up} {mosquito treatment for the yard|a spider spray around the house} {this summer|sometime|for later}",
   "we'd like {rodent-proofing|the attic sealed up} {before winter|sometime|next month}, nothing urgent",
  ]},
 "garage_doors": {
  "emergency": [
   "the garage door spring {snapped|broke} and my car is {stuck inside|trapped}, I need it for {work|my shift} {this morning|right now}",
   "the garage door {came off the track|is off the rails} and is {hanging crooked|about to fall}",
   "the garage door {is stuck open|won't close} and {I can't leave the house unlocked overnight|the whole garage is wide open right now}",
   "{a cable snapped|the cable broke} and the door {slammed down|is dangling} {on one side|halfway}, {it's not safe|I'm scared to touch it}",
  ],
  "soon": [
   "the garage door opener {only works half the time|is hit or miss}",
   "the door is {really loud|squeaky} and {jerky|shaky} when it {opens|goes up}",
   "the {remote|keypad} {stopped working|won't open the door} but the wall button still works",
   "the door {reverses|bounces back up} {before it closes|when it hits the floor}",
   "a {bottom seal|weather strip} {is torn|fell off} and {water gets in|leaves come under}",
  ],
  "flexible": [
   "want a quote on a new {insulated|carriage style|steel} garage door",
   "looking to add a {smart opener|quieter belt-drive opener}",
   "{could you|can you} {service|tune up} {the garage door|both garage doors} {sometime|next month|when convenient}",
  ]},
 "appliance_repair": {
  "emergency": [
   "the dishwasher is leaking all over the kitchen floor and {won't stop|the water keeps coming}",
   "the {washer|washing machine} {won't stop filling|is overflowing} and {water is everywhere|the laundry room is flooding}",
   "the {stove|oven} {won't turn off|is stuck on high} and {it's getting really hot|smoke is coming out}",
   "{the dryer|our dryer} {is smoking|smells like it's burning} {and it's still hot|even after I turned it off}",
  ],
  "soon": [
   "the fridge isn't cooling and {the milk went warm|everything is getting soft}",
   "the {washer|washing machine} {won't spin|won't drain|stops mid-cycle}",
   "the oven won't heat past {200|250|300}",
   "the {dryer|dryer drum} {runs but doesn't heat|takes three cycles to dry}",
   "the {freezer|ice maker} {is frosting up|stopped making ice}",
   "{the|our} {microwave|dishwasher} {won't start|shows an error code} {every time|now}",
  ],
  "flexible": [
   "want the dryer vent cleaned {sometime|this fall|when you can}",
   "need a new range hood installed {next month|sometime|whenever}",
   "{can you|could you} {install|hook up} {a new dishwasher we bought|a gas range} {next week or later|sometime|when convenient}",
   "{looking for|want} {a yearly check on our appliances|a quote to install a wall oven}, no rush",
  ]},
 "locksmith": {
  "emergency": [
   "I'm locked out of my {house|home} and my {toddler|baby|little one} is inside",
   "locked out and it's {freezing|below zero|pouring rain} out here",
   "{someone broke in|we had a break-in} {last night|this morning} and the {front door lock is smashed|back door won't lock}",
   "{my key snapped|the key broke off} in the front lock and {I can't get in|I'm stuck outside} {with the stove on|with my dog inside}",
  ],
  "soon": [
   "the front door lock is {sticking|stiff} and hard to turn",
   "lost my only {back door|garage} key",
   "the {deadbolt|lock} {doesn't line up|won't catch} {anymore|unless I push the door hard}",
   "{the|our} {keypad lock|smart lock} {keeps jamming|is acting flaky}",
  ],
  "flexible": [
   "want all the locks rekeyed {after moving in|sometime this month|when convenient}",
   "looking for a {smart lock|keypad deadbolt} install",
   "{could you|can you} quote {a safe opening|new locks on the shed and gate} {sometime|later on|for next month}",
  ]},
 "landscaping": {
  "emergency": [
   "a {big tree|huge oak|tree} fell across the driveway in the storm and {we can't get out|it's blocking the cars}",
   "{a big limb|a tree} is {leaning on|resting on} {the power line to the house|the roof} after the storm and {it's creaking|it could fall any minute}",
   "a {tree|dead tree} {came down|fell} {on the fence and porch|onto the shed} and {it's still shifting|branches are hanging over the walkway}",
  ],
  "soon": [
   "the sprinkler line {broke|cracked} and the yard is {a swamp|flooded in one corner}",
   "the grass is {a foot tall|way overgrown}, need a mow this week",
   "{a dead tree|a big dead branch} {is leaning|is hanging} toward the {house|driveway} and {it worries me|it looks risky}",
   "{the|our} {hedges|bushes} are {blocking the sidewalk|overgrown into the path} and the HOA {sent a notice|gave us a week}",
   "{storm debris|fallen branches} {cover the yard|are all over the lawn} and need clearing",
  ],
  "flexible": [
   "want a quote for {spring|fall} cleanup",
   "looking for {weekly|biweekly} lawn care this season",
   "want new {flower beds|garden beds|shrubs} put in",
   "{thinking about|interested in} {a paver patio|new sod|a retaining wall} {next year|this summer|sometime}",
   "{could you|can you} {quote|price} {mulching the beds|aerating the lawn|tree trimming} {sometime|in the fall|for later}",
  ]},
 "cleaning": {
  "emergency": [
   "a pipe leak soaked the carpet and we have {guests|family} arriving {tonight|in a few hours}",
   "{the dog|our puppy} {got sick|had an accident} all over the {house|living room} and {my in-laws arrive tonight|we're hosting tonight}",
   "{a sewer backup|a toilet overflow} {left a mess|got all over the bathroom floor} and {it smells really bad|we can't use the bathroom} {right now|tonight}",
  ],
  "soon": [
   "need a deep clean before our {move-out|end of lease} inspection",
   "need a {post-party|after-party} cleanup",
   "{we're listing the house|we're selling} {next week|soon} and need it {cleaned top to bottom|spotless for photos}",
   "{the|our} {oven|bathrooms} {are really grimy|need a serious scrub} before {family visits this weekend|the holidays}",
   "need {a move-in clean|the new place cleaned} before we {move in this weekend|get the keys Friday}",
  ],
  "flexible": [
   "looking for {biweekly|weekly|monthly} house cleaning",
   "want a quote for {carpet|upholstery|rug} cleaning",
   "want the {windows|gutters and windows} cleaned {sometime next month|this spring|whenever}",
   "{could you|can you} quote {a regular cleaning plan|a one-time spring clean} for a {two bedroom|three bedroom|small} house",
  ]},
 "painting": {
  "emergency": [],
  "soon": [
   "need the {living room|whole downstairs} repainted before the house goes on the market",
   "water damage left a big {patch|stain} on the ceiling that needs painting",
   "{the|our} {front door|porch railing} is {peeling badly|flaking} and we have {an inspection|showings} {next week|soon}",
   "need {touch-ups|the hallway painted} before {our tenants move in|the new tenants arrive} {next week|in a few days}",
  ],
  "flexible": [
   "want a quote to paint the {exterior|outside of the house} {this summer|next spring|sometime}",
   "thinking about repainting the {kitchen cabinets|trim|stairway}",
   "want {two bedrooms|the nursery|the basement} painted sometime",
   "{could you|can you} quote {staining the deck|painting the fence|a feature wall} {for next month|eventually|when you can}",
  ]},
 "water_damage": {
  "emergency": [
   "the basement has {3|4|several} inches of water after the storm",
   "a pipe burst upstairs and water is coming through the ceiling",
   "the washing machine hose {blew|split} and flooded the {laundry room|hallway}",
   "{the sump pump died|our sump pump failed} and {water is rising in the basement|the basement is flooding} {right now|fast}",
   "{the river|the creek} {came up|overflowed} and {water is in the house|there's water across the first floor}",
  ],
  "soon": [
   "there's a musty smell and some mold after a leak {last week|a few days ago}",
   "the drywall is still damp from a leak{| we had}",
   "{the carpet|the floor under the sink} {is still wet|feels spongy} {days after|since} {a leak|the dishwasher leaked}",
   "{black spots|mold} {are showing up|appeared} on the {bathroom ceiling|basement wall} since {the leak|the flood}",
  ],
  "flexible": [
   "want an inspection for old water damage before we buy",
   "{could you|can you} {check|test} {the basement for moisture|for old mold} {sometime|before we finish the basement|when convenient}",
   "looking for a quote to {waterproof the basement|seal the crawlspace} {next year|eventually|this summer}",
  ]},
 "chimney": {
  "emergency": [
   "{smoke is pouring|smoke is coming} {back into the living room|into the house} from the fireplace and {we can't get it to stop|the alarms are going off}",
   "{I think we had|there was} a chimney fire {tonight|just now}, {loud roaring|flames out the top} and {now it smells like burning|the bricks are hot}",
   "{bricks fell|part of the chimney crumbled} {off the roof|onto the driveway} {in the storm|this morning} and {more look loose|it looks like more could fall}",
  ],
  "soon": [
   "the fireplace {smells like a campfire|smells smoky} {even when it's not lit|for days}",
   "{an animal|a bird|a raccoon} is {stuck|living} in the chimney{| and we hear it}",
   "the {chimney cap|crown} is {cracked|missing} and {water drips into the firebox|rain gets in}",
   "the fireplace {doesn't draw well|smokes a little} {when we light it|at first}",
  ],
  "flexible": [
   "want our chimney {swept|cleaned and inspected} before {winter|the holidays}",
   "looking for a quote on {a chimney liner|a new chimney cap|repointing the chimney}",
   "{could you|can you} {inspect|look at} the chimney {before we buy the house|sometime this fall|when you can}",
  ]},
 "pool_spa": {
  "emergency": [
   "the pool {pump|heater} is {sparking|smoking} and {there's a burning smell|it tripped the breaker twice}",
   "the pool safety fence gate {broke|won't latch} and {we have toddlers|the kids next door} {around|over} {right now|today}",
   "{a pipe|the main line} to the pool {burst|split} and water is {flooding the yard|running toward the house} {right now|fast}",
  ],
  "soon": [
   "the pool {turned green|is cloudy} {over the weekend|after the storm}",
   "the pool pump is {really loud|losing prime|making a screeching noise}",
   "the {hot tub|spa} {won't heat|keeps showing an error}",
   "{the pool|the spa} is losing {about an inch|water} {a day|every day}{| and we think there's a leak}",
  ],
  "flexible": [
   "want a quote on {weekly pool service|opening the pool in spring|closing the pool for winter}",
   "looking to {replace the pool liner|resurface the pool|add a pool heater} {next season|sometime|next year}",
   "{could you|can you} quote {a new hot tub cover|spa maintenance} {sometime|for later|when convenient}",
  ]},
 "window_glass": {
  "emergency": [
   "{a window shattered|the sliding door glass shattered} {in the storm|when a branch hit it} and {rain is blowing in|there's glass all over the floor}",
   "{someone broke|a burglar smashed} our {back door window|front window} {last night|an hour ago} and {it's wide open|we can't lock up}",
   "a {kid's ball|baseball} went through the {bedroom|living room} window and {there are sharp shards hanging|it's freezing air pouring in}",
  ],
  "soon": [
   "a window {won't open|is stuck shut} {in the bedroom|upstairs}",
   "the {double-pane|front} window is {foggy between the panes|fogged up inside the glass}",
   "{a crack|a long crack} is {spreading|growing} across the {patio door|kitchen window} glass",
   "the {sliding door|patio slider} {is hard to slide|jumps off the track}",
  ],
  "flexible": [
   "looking for a quote to replace {all our windows|the old single-pane windows}",
   "want {new screens|storm windows} made {sometime|before summer|eventually}",
   "{could you|can you} quote {a shower glass door|a new mirror wall|a bay window} {for next month|sometime|later}",
  ]},
 "fencing": {
  "emergency": [
   "the storm {knocked our fence down|flattened a whole section of fence} and {our dog keeps getting out onto the road|the dogs can run straight into traffic}",
   "{our pool fence|the fence around the pool} {blew over|came down} and {the neighbors have small kids|little kids live next door}",
   "a car {hit our fence|crashed through the fence} {last night|this morning} and {posts are hanging over the sidewalk|broken boards are everywhere}",
  ],
  "soon": [
   "{a few|some} fence {boards|pickets} {blew out|came loose} {in the wind|last week}",
   "the {gate|side gate} {sags|drags on the ground} and won't latch",
   "{a fence post|two posts} {is leaning|are leaning} {badly|more every day}",
   "the {neighbor's dog|deer} {keep getting through|got through} a gap in the fence",
  ],
  "flexible": [
   "want a quote for a new {privacy fence|cedar fence|vinyl fence} {this spring|next year|sometime}",
   "looking to {stain|seal} the fence {sometime|this summer|when it's warmer}",
   "{could you|can you} quote {a new gate|fencing the backyard|replacing the old chain link} {later on|for next season|when convenient}",
  ]},
}

# Vague problem statements (problem_details missing). Trade still recoverable.
VAGUE = {
 "plumbing": ["something's wrong with the plumbing", "having a plumbing problem", "need a plumber", "issue with the pipes"],
 "hvac": ["the heating/AC thing is acting up", "the HVAC isn't right", "having a furnace issue", "something's off with the AC"],
 "roofing": ["the roof needs looking at", "think we have a roof problem", "need a roofer", "something's up with the roof"],
 "electrical": ["having electrical issues", "need an electrician", "something electrical is wrong", "power problem in the house"],
 "pest_control": ["we have a bug problem", "need pest control", "got some critters", "pest issue at our place"],
 "garage_doors": ["the garage door is broken", "garage door problem", "need garage door help", "garage door is acting weird"],
 "appliance_repair": ["an appliance is broken", "need an appliance repair", "one of our appliances quit", "appliance trouble"],
 "locksmith": ["need help with a lock", "need a locksmith", "lock problem", "having door lock trouble"],
 "landscaping": ["need yard work", "need help with the yard", "need a landscaper", "the yard needs attention"],
 "cleaning": ["need cleaning", "need a cleaner", "looking for cleaning help", "the house needs a cleaning"],
 "painting": ["need some painting done", "need a painter", "looking for painting help", "painting job"],
 "water_damage": ["we have some water damage", "water damage issue", "had some water get in", "need water damage help"],
 "chimney": ["need someone for the chimney", "chimney issue", "fireplace problem", "something wrong with the chimney"],
 "pool_spa": ["need pool help", "pool problem", "issue with the hot tub", "need a pool guy"],
 "window_glass": ["need a window fixed", "glass problem", "window issue", "need some glass work"],
 "fencing": ["need fence work", "fence problem", "need a fence guy", "fence needs fixing"],
}
# Vague texts still carry an urgency cue so urgency stays labelable.
VAGUE_URG = {
 "emergency": ["it's really bad right now, please hurry", "it's an emergency", "it's an emergency, it's happening right now",
               "this is urgent, it's getting worse by the minute", "it's dangerous right now"],
 "soon": ["would like it fixed this week", "kind of urgent but not crazy", "hoping to get it fixed in the next few days",
          "not an emergency but needs fixing soon", "can wait a day or two"],
 "flexible": ["no rush at all", "whenever you have time next month", "just getting quotes for now",
              "not urgent, sometime this season", "planning ahead, no hurry"],
}

FIRST = ["Dana", "Marcus", "Priya", "Tom", "Keisha", "Luis", "Emily", "Raj", "Hannah", "Owen", "Sofia",
         "Grace", "Andre", "Mei", "Caleb", "Nadia", "Brett", "Fatima", "Jake", "Lena", "Victor", "Chloe",
         "Sam", "Rosa", "Derek", "Amara", "Kyle", "Ines", "Wes", "Tasha", "Hector", "Joy", "Darnell",
         "Yuki", "Bianca", "Frank", "Leah", "Omar", "Molly", "Trevor", "Ana", "Gus", "Ruth", "Pete",
         "Imani", "Colin", "Esther", "Diego", "Bonnie", "Arjun"]
LAST = ["Miller", "Ortiz", "Shah", "Nguyen", "Brooks", "Kowalski", "Reed", "Patel", "Hayes", "Lopez",
        "Bennett", "Kim", "Carter", "Diaz", "Foster", "Ward", "Olsen", "Murphy", "Greene", "Castillo",
        "Novak", "Price", "Singh", "Baker", "Duval", "Hughes", "Moreno", "Sato"]
STREETS = ["Maple Ave", "Oak St", "Cedar Ln", "Birch Rd", "Elm Ct", "Willow Dr", "Pine St", "Lakeview Blvd",
           "Hillcrest Rd", "Sunset Way", "Ridge Ave", "Mill St", "Chestnut St", "Harbor Rd", "Meadow Ln",
           "Quarry Rd", "Prospect Ave", "Juniper Ct", "Orchard Way", "Spruce Dr", "Garfield St", "Linden Pl"]
CITIES = ["Springfield", "Riverton", "Fairview", "Lakewood", "Greenville", "Brookside", "Milford", "Ashland",
          "Clayton", "Westbrook", "Oakdale", "Newport", "Hollis", "Kingsley", "Marlow", "Pine Hill"]

# Availability phrases (count as preferred_time GIVEN).
TIMES = ["I'm home after 5pm on weekdays", "mornings work best for me", "anytime Saturday",
         "I can do Tuesday or Wednesday afternoon", "I work from home so anytime", "best is between 9 and noon",
         "I'm free tomorrow after lunch", "weekends are best", "any weekday before 3", "Thursday morning works",
         "evenings after 6 are good", "I'm around all day Friday", "Monday or Tuesday would be ideal",
         "I'm off on Wednesdays so that day is best", "early mornings, I leave at 9"]
TIMES_EMERG = ["I'm home right now", "I'll be here all night", "I'm here now and not going anywhere",
               "someone is home all day today"]

OPENERS = ["Hi,", "Hello,", "Hey there,", "Hi there.", "Good morning,", "Good evening,", "Hey,", "Hello there,", ""]
CLOSERS = ["Thanks!", "Thank you.", "Please let me know.", "Appreciate it.", "", "thx", "Thanks in advance.",
           "Hope to hear back.", "Cheers.", "ty"]
# Chatty filler: no address, phone, availability or urgency information.
FILLER = ["We found you on Google.", "My neighbor recommended you.", "We just moved into this house.",
          "My husband tried to fix it himself and made it worse.", "Never had this happen before.",
          "Sorry for the long message.", "I'm not very handy so I have no idea what I'm looking at.",
          "We've lived here about twelve years.", "My wife said I should reach out.",
          "Saw your truck in the neighborhood.", "First time using a company like yours.",
          "The last guy we called never showed up.", "I rent, but the landlord said I can call someone.",
          "Our old company retired.", "Not sure if this is something you handle."]
PANIC = ["PLEASE HELP", "Help!!", "omg please", "I'm freaking out", "please please hurry", "HELP"]
CHANNELS = ["web_form", "sms", "facebook_dm", "instagram_dm", "voicemail", "email"]
STYLES = ["neutral", "terse", "chatty", "typos", "panicked", "formal"]

# common misspellings used by the "typos" style
MISSPELL = {"basement": "basment", "furnace": "furnance", "definitely": "definately", "please": "pls",
            "because": "bc", "really": "realy", "ceiling": "cieling", "kitchen": "kitchn", "bathroom": "bathrom",
            "garage": "garge", "through": "thru", "tomorrow": "tmrw", "water": "watter", "leaking": "leeking",
            "breaker": "braker", "electrical": "electric", "chimney": "chimeny", "window": "windo",
            "something": "somthing", "thanks": "thx", "you": "u", "your": "ur"}
