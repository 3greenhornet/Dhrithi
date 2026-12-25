"""Invented people, for judging how steps are sorted into pieces (dhriti/pieces.py). The label was written with the text, before
any answer was seen; "-" = belongs to nothing. HOLD was not looked at while the prompt was made. Each person comes in two rounds,
because the second has to go on with pieces of the first. (kind s = search, a = asked an AI, minutes since the one before, chat, label, text)"""
TUNE = {
    "a flat and an exam": [[
        ("s", 0, "", "flat", "2 bedroom flat rent leipzig plagwitz"), ("s", 3, "", "flat", "is plagwitz loud at night"),
        ("a", 2, "c1", "flat", "what documents does a landlord in germany want"), ("a", 1, "c1", "flat", "and without a payslip?"),
        ("s", 40, "", "exam", "normal forms database explained 3nf bcnf"), ("a", 5, "c2", "exam", "quiz me on functional dependencies"), ("a", 4, "c2", "exam", "harder please"),
        ("a", 3, "c2", "flat", "can you write a short message to a landlord asking for a viewing"),
        ("s", 6, "", "-", "how old is dolly parton"), ("s", 15, "", "exam", "difference between 3nf and bcnf example table"), ("s", 4, "", "flat", "schufa certificate free copy"),
    ], [
        ("s", 900, "", "flat", "moving van hire leipzig price"), ("a", 4, "c3", "flat", "how many boxes for a 60 sqm household"), ("s", 60, "", "exam", "sql join exercises with solutions"),
        ("a", 5, "c2", "exam", "explain left join with my last example"), ("s", 9, "", "film", "films like the third man"), ("a", 2, "c4", "film", "is odd man out better than the third man"), ("s", 3, "", "film", "odd man out 1947 where to stream"),
    ]],
    "a shop and a bicycle": [[
        ("a", 0, "c1", "shop", "how do i price handmade candles"), ("a", 3, "c1", "shop", "what about postage"), ("s", 5, "", "shop", "etsy fees 2026"),
        ("s", 30, "", "bike", "rear derailleur skips on smallest cog"), ("s", 2, "", "bike", "indexing shimano 8 speed video"), ("a", 3, "c2", "bike", "it still jumps after indexing, worn cassette?"),
        ("s", 12, "", "shop", "candle wick size chart"), ("s", 2, "", "shop", "soy wax or beeswax for beginners"), ("a", 8, "c1", "shop", "make me a table of cost per candle"),
        ("s", 20, "", "-", "weather tomorrow bristol"), ("s", 5, "", "bike", "shimano hg41 cassette price"),
    ], [
        ("s", 1300, "", "shop", "product photo small objects white background phone"), ("a", 6, "c3", "shop", "write a description for a lavender candle, not cheesy"), ("a", 2, "c3", "shop", "shorter"),
        ("s", 50, "", "tour", "cycle route bristol to bath"), ("s", 3, "", "tour", "places to eat bath cheap"), ("s", 25, "", "bike", "chain whip how to use"), ("a", 4, "c4", "news", "why did the bridge in baltimore collapse"),
        ("a", 3, "c4", "news", "how long until it is rebuilt"),
    ]],
}
HOLD = {
    "code and a garden": [[
        ("a", 0, "c1", "app", "my flask app returns 500 when i upload a file"), ("a", 4, "c1", "app", "now it says request entity too large"), ("s", 2, "", "app", "flask max_content_length"),
        ("s", 45, "", "garden", "why are my tomato leaves curling"), ("s", 3, "", "garden", "tomato leaf curl virus or heat"), ("a", 5, "c2", "garden", "what can i spray that is safe for bees"),
        ("a", 6, "c1", "app", "should i store the uploads in s3 or on disk"), ("s", 2, "", "app", "s3 pricing small project"), ("a", 7, "c1", "job", "can you also look at my cv, is one page enough"),
        ("s", 4, "", "job", "junior python developer cv example"), ("s", 30, "", "-", "bee gees members alive"), ("a", 3, "c2", "garden", "yes the second one, how often"),
    ], [
        ("s", 1000, "", "job", "python interview questions junior"), ("a", 3, "c3", "job", "ask me five python interview questions one by one"), ("a", 5, "c3", "job", "a generator keeps its state between calls"),
        ("s", 20, "", "app", "boto3 upload file example"), ("a", 4, "c4", "app", "is it bad to put aws keys in the code"), ("s", 60, "", "garden", "when to pick green tomatoes before frost"), ("s", 2, "", "garden", "green tomato chutney recipe"),
        ("s", 15, "", "snake", "biggest python ever found"), ("s", 2, "", "snake", "can a python eat a deer"),
    ]],
    "a wedding, a language and a phone": [[
        ("s", 0, "", "wedding", "wedding guest dress autumn barn"), ("a", 4, "c1", "speech", "help me with a best friend speech, 3 minutes"), ("a", 3, "c1", "speech", "less jokes about the ex"),
        ("s", 10, "", "italian", "passato prossimo essere or avere"), ("a", 2, "c2", "italian", "give me ten sentences to translate"), ("a", 6, "c2", "italian", "ho andato al mercato"),
        ("s", 35, "", "phone", "pixel 9a battery swelling"), ("s", 2, "", "phone", "pixel battery replacement cost near me"), ("a", 4, "c3", "phone", "is it dangerous to keep using it"),
        ("s", 8, "", "wedding", "wedding present for a couple who has everything"), ("s", 14, "", "-", "15 usd in eur"), ("a", 3, "c2", "italian", "why is it sono andato"),
    ], [
        ("a", 1100, "c1", "speech", "make the ending warmer"), ("s", 5, "", "speech", "how to calm down before speaking in public"), ("s", 40, "", "phone", "transfer whatsapp to new phone without old battery"),
        ("s", 3, "", "phone", "pixel 9a or pixel 10a"), ("s", 30, "", "italian", "italian podcast for beginners slow"), ("a", 5, "c4", "history", "who were the borgias"), ("a", 3, "c4", "history", "was lucrezia really a poisoner"), ("s", 4, "", "history", "borgia apartments vatican"),
    ]],
}
