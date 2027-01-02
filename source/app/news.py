"""What each version added, in the words of the window that opens after an update. It shows all that came since the app was last opened.
Every new version gets a line of its own at the end; the older ones stay."""

NEWS = [                                       # (VERSION, NAME, [what is new])
    (9, '1.8', [
        '"Paint both sides" now works on the flat texture too, also for the eyes.',
        'Every layer now lies on top of the ones below it, so markings you covered stay covered. The "Keep coat detail" blending is gone.',
    ]),
    (10, '1.9', [
        'Horses you add to a game now have the special animations of their breed: the trick with Space while standing still, the special gait with Shift while speeding up from a walk.',
        'From 2025 on the game itself unlocks both at horse level 7. The gait works from 2016 on.',
        'The games of 2014 to 2016 had no key for a trick, so the app also changes a few bytes of the game program there. Removing the horses puts them back. If the game program is not one the app knows, it is left alone, and the horses there do no trick.',
        'A horse you buy keeps its own coat and mane, also when the game server was already running when you added it. Before, it could turn into a bay with odd legs.',
        'Horses you placed or bought earlier get all this as soon as you open Add to game and choose that game, while the game is closed.',
        'From now on an update is shown right when you open the app, and the app then closes and opens again by itself.',
    ]),
    (11, '1.9.1', [
        'Removing a horse while the game is running no longer damages the game files. Before, the game could crash at every start afterwards.',
        'If that happened to your game: close it, open Add to game and choose it. It is repaired at once.',
        'A horse that a friend on your server has bought is now kept for them when you remove it.',
    ]),
    (12, '1.9.2', [
        'The rider of the moose sits in the middle and on its back, no longer sunken in. A moose you placed before is corrected when you open Add to game with that game closed.',
        'Magic horses and effects: the app now looks into the files of your game. In 2016 and older games they can be used too, if somebody built them into that game.',
    ]),
    (13, '1.10', [
        'The 3D view was mirrored: left and right are now the same as in the game and on the flat texture, also in exported models.',
        'Images and copied parts can be flipped sideways and upside down. Pull a corner to resize them, or the middle of a side to stretch them.',
        'Manage horses has an Edit button: change the coat, mane, name, price and other details of a horse you already placed. Horses that were already bought change too.',
        'Manage horses can also delete everything of a horse you made, even for players who bought it. Whoever rides it gets on their starter horse.',
    ]),
    (14, '1.11', [
        'Playing with friends: a friend\'s game crashed when somebody rode an added horse near them, because it did not have that horse. Manage horses now has "Share with friends", which makes one file with all your horses.',
        'Your friends open that file with "Open a friend\'s horses" in Manage horses. Then they can see your horses, buy them and ride near them. Their own horses stay.',
        'Send a new file whenever you add, change or move a horse. Manage horses reminds you when your friends need one.',
    ]),
    (15, '1.12', [
        'Stencils no longer leave holes along the belly, the inner legs and the socks, and smear and blend work there too. A few older horses can still have a tiny speck between the hind legs or under the tail.',
        'In the 2018 game, the Lusitano, Jorvik Connemara, North Swedish Horse, Jorvik Pony and Trakehner now turn their head into the turn. Horses you already placed are fixed when you open your game in Add to game.',
        '"Fill stencil" on the magic Nihili now fills the coat instead of the eyes.',
    ]),
    (16, '1.13', [
        'A saved game that still has a horse whose files were deleted could leave the screen black in the 2018 stable. The app now finds these horses when you open your game in Add to game, and offers to repair your saved games.',
        'Deleting a horse from the files while the server is open no longer takes away one that somebody just bought.',
        'The starter horse can no longer be deleted. If it was deleted from the files before, it comes back when you open your game in Add to game.',
    ]),
    (17, '1.14', [
        "In the games of 2014 to 2017, deleting one of the game's own horses from the files could take other parts of the game along when other horses had been added. The game then closed on a black screen, with every account. Only the horse you choose is deleted now.",
        'If this happened to your game, close the game and its server and open it once in Add to game: the app repairs it, and your saved games stay as they are.',
    ]),
    (18, '1.15', [
        'New: "Only after a quest". Your horse stays hidden until a player has finished the quest you choose, like the Welsh Ponies and Fjords of the game. You find it when you add or edit a horse. This works in the games from 2014 to 2023.',
        "New in Manage horses: you can delete the game's own horses completely, bought ones too. Only the starter horse stays.",
        "Horses of newer breeds no longer keep trotting on the spot when they stop. In games from before 2020 they now halt at once, like the game's own horses.",
        'Some of the newest breeds (such as the Westphalian, the Andalusian and the new Norwegian Fjord) no longer land from a jump in a standing pose. They gallop straight on. This is for games from before 2025.',
        'Horses you already placed get both when you open Add to game and choose that game, while the game is closed.',
        "After an update, this window now shows what every update added since you last opened the app, so you don't miss anything.",
    ]),
    (19, '1.16', [
        'Reins: in the games of 2020 and 2021, the reins of horses from the app could fly off in big loops. They now get the same kind of reins as the horses of the game itself.',
        'Horses you already placed are corrected when you open Add to game and choose that game, while the game is closed. Nobody has to buy a horse or a bridle again.',
    ]),
    (20, '1.17', [
        'New logo: a pink horseshoe with a star in a blue circle. The names at the top of the app match it now.',
    ]),
    (21, '1.18', [
        'The icon has a light pink ring now, so that you can see the whole circle on a dark taskbar.',
    ]),
]
