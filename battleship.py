import random
import re
from PIL import Image, ImageDraw, ImageFont
import numpy as np

font_name = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
image_path = None
pattern = re.compile(r'([a-zA-Z])\s*([a-zA-Z])')


class DonBattleShip:
    def __init__(self, channel_name="", iter_time=20):
        self.game_iter = iter_time
        self.player_info = {}
        self.idx_player = {}
        self.player_count = 0
        self.iter = 0
        self.current_hits = 0
        self.channel = channel_name
        self.colors = [
            "red", "green", "blue", "yellow", "orange", "purple", "cyan",
            "magenta", "lime", "pink", "darkred", "lavender", "brown", "beige",
            "maroon", "navy"
        ]
        self.text_colors = [
            "white", "white", "white", "black", "black", "black", "black",
            "black", "black", "black", "white", "black", "white", "black",
            "black", "black", "black", "black"
        ]
        self.last_input = 0
        self.user_marks = np.zeros((15, 15), dtype=np.int32)
        self.user_hit_masks = np.zeros((15, 15), dtype=np.int32)
        self.ended = False

    def game_pic(self):
        global image_path
        if image_path is not None:
            return image_path
        fontx = ImageFont.truetype(font_name, 36)
        image = self.draw_grid()

        png_image = Image.open('raul.png').convert('RGBA')
        w, h = png_image.size
        png_image = png_image.resize((w // 2, h // 2))
        image.alpha_composite(png_image, (170, 185))

        png_image = Image.open('bomb.png').convert('RGBA')
        w, h = png_image.size
        png_image = png_image.resize((w, h))
        image.alpha_composite(png_image, (70, 210))

        png_image = Image.open('battle_ship.png').convert('RGBA')
        w, h = png_image.size
        png_image = png_image.resize((w // 4, h // 4))
        image.alpha_composite(png_image, (180, 10))

        draw = ImageDraw.Draw(image)
        draw.text((50, 100), "Captain Don's\n   Battle ship", font=fontx, fill='darkblue')
        image_path = "capitan_don.png"
        image.save(image_path)
        return image_path

    @staticmethod
    def get_random():
        xx = random.randint(0, 14)
        yy = random.randint(0, 14)
        vertical = True if xx % 2 == 0 else False
        return (xx, yy, vertical)

    @staticmethod
    def place_ship(arr, block_size):
        x, y, v = DonBattleShip.get_random()
        if v:
            x1 = x + block_size - 1
            if x1 > 14:
                x = x - (x1 - 14)
                x1 = 14
            y1 = y
        else:
            y1 = y + block_size - 1
            if y1 > 14:
                y = y - (y1 - 14)
                y1 = 14
            x1 = x

        while True:
            ux = x - 1 if x > 0 else x
            ux1 = x1 + 1 if x1 < 14 else x1
            uy = y - 1 if y > 0 else y
            uy1 = y1 + 1 if y1 < 14 else y1
            subarr = arr[ux:ux1 + 1, uy:uy1 + 1]
            if subarr.sum() > 0:
                x, y, _ = DonBattleShip.get_random()
                if v:
                    x1 = x + block_size - 1
                    if x1 > 14:
                        x = x - (x1 - 14)
                        x1 = 14
                    y1 = y
                else:
                    y1 = y + block_size - 1
                    if y1 > 14:
                        y = y - (y1 - 14)
                        y1 = 14
                    x1 = x
            else:
                arr[x:x1 + 1, y:y1 + 1] = block_size
                break

        return (x, y, x1, y1)

    def create_battle_ships(self):
        self.ship_arr = np.zeros((15, 15), dtype=np.int32)
        for _ in range(5):
            DonBattleShip.place_ship(self.ship_arr, 1)
        for _ in range(4):
            DonBattleShip.place_ship(self.ship_arr, 2)
        for _ in range(3):
            DonBattleShip.place_ship(self.ship_arr, 3)
        for _ in range(2):
            DonBattleShip.place_ship(self.ship_arr, 4)
        DonBattleShip.place_ship(self.ship_arr, 5)
        self.ship_arr_mask = self.ship_arr > 0

    def draw_grid(self, show_user_marks=False, show_ship=False):
        font = ImageFont.truetype(font_name, 11)
        extra = 10
        width, height = 30 * 15 + 1, 30 * 15 + 1
        grid_size = 30

        image = Image.new('RGBA', (width + extra, height + extra), 'white')
        draw = ImageDraw.Draw(image)

        sea_color_arr = [(255, 255, 255), (0xCF, 0xF3, 0xFF)]
        grid_color = (100, 100, 255, 255)
        red_color = (0, 10, 255, int(0.7 * 255))
        i = 0
        letter_axis = "_ABCDEFGHIJKLMNOPQRSTUVWXYZ"

        tt = 0
        for y in range(extra // 2, height, grid_size):
            tt += 1
            i += 1
            j = 1
            for x in range(extra // 2, width, grid_size):
                sea_color = sea_color_arr[(tt + j) % 2]
                if show_ship:
                    block_size = self.ship_arr[j - 1, i - 1]
                    if block_size < 1:
                        j += 1
                        draw.rectangle([x, y, x + grid_size, y + grid_size], outline=grid_color)
                        continue
                    sea_color = "yellow"

                if show_user_marks:
                    player_numb = self.user_marks[j - 1, i - 1]
                    block_size = self.ship_arr[j - 1, i - 1]
                    if player_numb > 0:
                        name = self.idx_player[player_numb][:]
                        cl_idx = player_numb % len(self.colors)
                        clr = self.colors[cl_idx]
                        txt_color = self.text_colors[cl_idx]
                        draw_text = block_size >= 1
                        if block_size < 1:
                            clr = "black"
                        draw.rectangle([x, y, x + grid_size, y + grid_size], fill=clr, outline=grid_color)
                        if draw_text:
                            draw.text((x + 2, y + 3), name, font=font, fill=txt_color)
                        j += 1
                        continue

                draw.rectangle([x, y, x + grid_size, y + grid_size], fill=sea_color, outline=grid_color)
                ss = f'{letter_axis[j]} {letter_axis[i]}'
                draw.text((x + 5, y + 5), ss, font=font, fill=red_color)
                j += 1

        return image

    def add(self, player, word):
        '''
        1 true
        0 duplicate already marked in the map
        -1 error
        -2 player already tried in this iteration
        '''
        match = pattern.search(word)
        if not match:
            return -1

        ox = match.group(1).upper()
        oy = match.group(2).upper()
        if not ('A' <= ox <= 'O' and 'A' <= oy <= 'O'):
            return -1

        if player not in self.player_info:
            player_number = self.player_count + 1
            self.player_info[player] = [player_number, self.iter]
            self.idx_player[player_number] = player
            self.player_count += 1
        else:
            iterx = self.player_info[player][1]
            player_number = self.player_info[player][0]
            if iterx == self.iter:
                return -2

        xx = ord(ox[0]) - ord('A')
        yy = ord(oy[0]) - ord('A')
        if self.user_hit_masks[xx, yy] != 0:
            return 0

        self.user_marks[xx, yy] = player_number
        self.user_hit_masks[xx, yy] = 1
        self.last_input += 1
        self.player_info[player][1] = self.iter
        return 1

    def end(self):
        self.ended = True

    def inform(self, hidden=True):
        '''inform image, text and hits count'''
        img_path = None
        if hidden:
            hits = (self.user_hit_masks * self.ship_arr_mask).sum()
            last_hits = hits - self.current_hits
            if last_hits > 0:
                if last_hits == 1:
                    strx = (
                        "en: The Spy told us The Captain Don is sad as his ship got hit.\n"
                        "es: El Espía nos contó que el Capitán Don está triste porque su barco fue alcanzado.\n"
                    )
                else:
                    strx = (
                        "en: The Spy told us The Captain Don is very sad as his several ships got hit.\n"
                        "es: El Espía nos contó que el Capitán Don está muy triste porque varios de sus barcos fueron alcanzados.\n"
                    )
            else:
                strx = (
                    "en: The Spy told us The Captain Don is very happy, as his ships was not hit this time.\n"
                    "es: El Espía nos dijo que el Capitán Don está muy contento, ya que su barco no fue alcanzado esta vez.\n"
                )

            self.current_hits = hits
            strx += f"Total: {str(hits):>4}\nLast:  {str(last_hits):>4}\n"
            img = self.draw_grid(True)
            img_path = f"battle_ship_{self.channel}_{self.iter % 3}.png"
            img.save(img_path)
            return (strx, img_path)

        img = self.draw_grid(True, True)
        img_path = f"battle_ship_{self.channel}_{self.iter % 3}.png"
        img.save(img_path)

        strx = "Top Scorer:\n"
        scor = {}
        player_numbs = self.user_marks * self.ship_arr_mask
        for i in range(15):
            for j in range(15):
                if player_numbs[i, j] > 0:
                    pl_numb = player_numbs[i, j]
                    scor[pl_numb] = scor.get(pl_numb, 0) + 1

        sorted_data = sorted(scor.items(), key=lambda item: item[1], reverse=True)[:5]
        for k, v in sorted_data:
            strx += f"{self.idx_player[k]:>20}   {v}\n"

        return (strx, img_path)

    def result(self):
        return self.inform(False)

    def still_ships(self):
        if self.ended:
            return False
        if self.current_hits >= 1 * 5 + 2 * 4 + 3 * 3 + 4 * 2 + 5:
            return False
        return True

    def rules(self):
        return (
            "\nen: Don is a fierce captain having many ships. You and your friend's job is to hit his ships as many as you can. "
            "For that, you should write a coordinate each iteration. For example: AA or BC or FG. Each time, you will be informed by the spy if there was a hit or not. "
            "To end the game before destroying all ships, just type 'ship end' or 'battleship end'. "
            "At the end, top scorers will be listed. If players do not do anything several times, the spy will end the game for us. "
            "\nes: Don es un capitán feroz que tiene muchos barcos. El trabajo de usted y su amigo es alcanzar sus barcos tantos como puedan. "
            "Para eso, deben escribir las coordenadas en cada iteración. Por ejemplo: AA o BC o FG. Cada vez, el espía le informará si hubo un impacto o no. "
            "Para terminar el juego antes de destruir todos los barcos, simplemente escriba 'ship end', 'battleship end'. "
            "Al final, aparecerán los mejores puntajes. Si los jugadores no hacen nada varias veces, el espía finalizará el juego para nosotros.\n"
        )

    def start_yield(self):
        self.iter = 0
        self.player_info = {}
        self.idx_player = {}
        self.last_input = 0
        self.current_hits = 0
        self.player_count = 0
        self.create_battle_ships()
        self.user_marks = np.zeros((15, 15), dtype=np.int32)
        self.user_hit_masks = np.zeros((15, 15), dtype=np.int32)
        yield ("start", self.game_iter)

        last_input = self.last_input
        consecutive_idle_count = 0
        max_idle_count = 5
        while self.still_ships():
            self.iter += 1
            yield ("inform", self.game_iter)
            if last_input >= self.last_input:
                consecutive_idle_count += 1
                if consecutive_idle_count >= max_idle_count - 1:
                    break
            else:
                last_input = self.last_input
                consecutive_idle_count = 0

        yield ("result", 0)
