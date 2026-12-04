from PIL import Image, ImageDraw, ImageFont
import random

font_name = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
image_path = None


class Basta:
    def __init__(self, game_time_in_seconds=180):
        self.words = {}
        self.player_words = {}
        self.game_time = game_time_in_seconds
        self.cat = None
        self.letter_list = []
        self.ended = False
        self.categories = [
            "Animals",
            "Countries",
            "Fruits",
            "Vegetables",
            "Cities",
            "Colors",
            "Professions",
            "Brands",
            "Movies",
            "Books",
            "Famous People",
            "Sports",
            "Foods",
            "Plants",
            "Songs",
            "Languages",
            "Flowers",
            "TV Shows",
            "Car Brands"
        ]
        self.categories_es = [
            "Animales",
            "Países",
            "Frutas",
            "Verduras",
            "Ciudades",
            "Colores",
            "Profesiones",
            "Marcas",
            "Películas",
            "Libros",
            "Personajes famosos",
            "Deportes",
            "Alimentos",
            "Plantas",
            "Canciones",
            "Idiomas",
            "Flores",
            "Programas de televisión",
            "Marcas de coches"
        ]
        self.letters = list("ÑABCDEFGHIJKLMNOPQRSTUVWXYZ")
        self.letters_set = set(self.letters)
        self.image = None

    def game_pic(self):
        global image_path
        if image_path is None:
            texts = self.categories + self.categories_es + self.categories + self.categories_es
            fontx = ImageFont.truetype(font_name, 32)
            random.seed(10)

            width, height = 400, 400
            image = Image.new('RGBA', (width, height), (255, 255, 255, 255))
            draw = ImageDraw.Draw(image)

            sizexx = [14, 36, 18, 22, 24, 28]
            draw.text((30, 100), 'Basta Juego', font=fontx, fill='darkblue')

            for text in texts:
                x = random.randint(0, width - 50)
                y = random.randint(0, height - 50)
                font = ImageFont.truetype(font_name, sizexx[random.randint(0, len(sizexx) - 1)])
                angle = random.randint(0, 360)
                color = (random.randint(0, 255), random.randint(0, 255), random.randint(0, 255), int(0.5 * 255))

                text_image = Image.new('RGBA', (200, 100), (255, 255, 255, 0))
                text_draw = ImageDraw.Draw(text_image)
                text_draw.text((10, 10), text, font=font, fill=color)

                rotated_text_image = text_image.rotate(angle, expand=1)
                image.paste(rotated_text_image, (x, y), rotated_text_image)

            png_image = Image.open('raul.png').convert('RGBA')
            w, h = png_image.size
            png_size = (w // 2, h // 2)
            png_image = png_image.resize(png_size)
            image.alpha_composite(png_image, (30, 130))

            image.save("basta.png")
            image_path = "basta.png"

        return image_path

    def rules(self):
        formatted_string = (
            "en:\n\t Basta game. We will give you a category and 5 initial letters and some time. "
            "You should write words related to that category with those given initial letters. Scores are calculated 1 point for 1 letter. "
            "But if the words were written by other users, its score will be divided by duplicate count. You should separate words with ; "
            "for example: apple; banana; Aston Martin; Mercedes Benz Duplicate words and their count will be indicated (dup: count) and rejected words will be indicated by (-x-) "
            "\nes:\n\t Basta juego. Te daremos una categoría y 5 letras iniciales y tiempo. "
            "Debes escribir palabras relacionadas con esa categoría con las letras iniciales dadas. Los puntajes se calculan 1 punto por 1 letra. "
            "Pero si las palabras fueron escritas por otros usuarios, su puntaje se dividirá por el recuento de duplicados. "
            "Debes separar las palabras con ;. Por ejemplo: manzana; plátano; Aston Martin; Mercedes Benz "
            "Palabras duplicadas y su recuento se indicarán (dup: contar) y las palabras rechazadas se indicarán con (-x-)"
        )
        return formatted_string

    def end(self):
        self.ended = True
        print(self.ended)

    def start_yield(self):
        '''use it with range or next
           "start|inform|result",gg,self.categories[indx],self.categories_es[indx],self.letter_list, rest time in seconds
        '''
        self.words = {}
        self.player_words = {}

        gg = 10
        indx = random.randint(0, len(self.categories) - 1)
        self.cat = indx
        self.letter_list = []
        while len(self.letter_list) < 5:
            tt = random.randint(0, len(self.letters) - 1)
            sl = self.letters[tt]
            if sl not in self.letter_list:
                self.letter_list.append(sl)
        self.ended = False
        yield ("start", gg, self.categories[indx], self.categories_es[indx], self.letter_list, self.game_time)
        rest = self.game_time - gg
        if self.ended:
            yield ("result", 0, '', '', [], 0)
            return
        while rest > 0 and not self.ended:
            yield ("inform", gg, '', '', [], rest)
            rest -= gg
        yield ("result", 0, '', '', [], 0)

    def get_stripped(self, w):
        wx = w.upper()
        ss = ''
        for wi in wx:
            if wi in self.letters_set:
                ss += wi
        return ss

    def add(self, player, words):
        wList = words.split(";")
        for w in wList:
            wx = self.get_stripped(w)
            if len(wx) < 1:
                continue

            self.words[wx] = self.words.get(wx, 0) + 1
            if player not in self.player_words:
                self.player_words[player] = {w}
            else:
                self.player_words[player].add(w)

    def result(self):
        scores = []
        strx = ""
        for p in self.player_words.keys():
            strx += f"{p}:\n"
            total_score = 0
            for w in self.player_words[p]:
                wx = self.get_stripped(w)

                if wx[0] not in self.letter_list:
                    strx += f" {w.strip()} (-x-)"
                    continue
                common = self.words[wx]
                count = len(wx)
                if self.words[wx] > 1:
                    score = count / common
                else:
                    score = count
                strx += f" {w.strip()}"
                if common > 1:
                    strx += f" (dup: {common} score: {score})"
                else:
                    strx += f" (score: {score})"

                total_score += score
            strx += f"\n\n---------Score/Puntaje: {total_score:.2f}----------\n\n"
            scores.append((p, total_score))
        sorted_list = sorted(scores, key=lambda x: x[1], reverse=True)
        i = 1
        for p, s in sorted_list:
            fx = f"{s:.2f}"
            strx += f"{str(i):>3}. {p:<44}  {fx:>9} \n"
            i += 1

        return strx
