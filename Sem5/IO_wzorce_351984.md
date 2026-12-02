# Zadania 1-8

## Zadanie 1 - Klocki

### Wzorzec

Dekorator

### Wyjaśnienie

Mamy dwa bazowe rodzaje: metalowy i drewniany. Każdy z nich może mieć kombinację 4 cech (malowanie,szlifowanie etc.), tworzenie każdej klasy przez dziedziczenie zajęło by za dużo czasu i kodu i siły. Dlatego tworzymy sobie bazowe rodzaje jako komponenty, a te 4 cechy jako dekoratory, i obsługuje je abstrakcyjny dekorator.

### Zarys kodu

```Java
interface Block {
    String describe();
}


class MetalBlock implements Block {
    public String describe() { return "Klocek metalowy"; }
}

class WoodenBlock implements Block {
    public String describe() { return "Klocek drewniany"; }
}


abstract class BlockDecorator implements Block {
    protected final Block inner;
    BlockDecorator(Block inner) { this.inner = inner; }
}


class PaintedBlock extends BlockDecorator {
    PaintedBlock(Block inner) { super(inner); }
    public String describe() { return inner.describe() + ", malowany"; }
}

class RadioactiveBlock extends BlockDecorator {
    RadioactiveBlock(Block inner) { super(inner); }
    public String describe() { return inner.describe() + ", radioaktywny"; }
}
```

### Relacje

Relacje: MetalBlock, WoodenBlock oraz BlockDecorator implementują interfejs Block, BlockDecorator przechowuje referencję do obiektu Block, konkretne cechy dziedziczą po BlockDecorator.

---

## Zadanie 2 - Robot

### Wzorzec

Dekorator

### Wyjaśnienie

W trakcie gry, na bieżąco ulepszamy jakieś cechy robota. Dzięki dekoratorowi możemy na bazowy obiekt nakładamy te ulepszenia, i znowu oszczędzamy sobie czas bo nie musimy tworzyć podklas i nie modyfikujemy też klasy bazowej

### Zarys kodu

```Java
interface Robot {
    int getSpeed();
    int getAttackPower();
    int getShield();
}


class BasicRobot implements Robot {
    public int getSpeed()       { return 10; }
    public int getAttackPower() { return 5; }
    public int getShield()      { return 0; }
}


abstract class RobotUpgrade implements Robot {
    protected final Robot inner;
    RobotUpgrade(Robot inner) { this.inner = inner; }

    public int getSpeed()       { return inner.getSpeed(); }
    public int getAttackPower() { return inner.getAttackPower(); }
    public int getShield()      { return inner.getShield(); }
}


class UpgradeSpeed extends RobotUpgrade {
    UpgradeSpeed(Robot inner) { super(inner); }
    public int getSpeed() { return inner.getSpeed() + 15; }
}

class UpgradeWeapon extends RobotUpgrade {
    UpgradeWeapon(Robot inner) { super(inner); }
    public int getAttackPower() { return inner.getAttackPower() + 20; }
}

class UpgradeShield extends RobotUpgrade {
    UpgradeShield(Robot inner) { super(inner); }
    public int getShield() { return inner.getShield() + 30; }
}
```

### Relacje

BasicRobot i RobotUpgrade implementują Robot, RobotUpgrade opakowuje instancję Robot i deleguje do niej wywołania, konkretne części dziedziczą po RobotUpgrade i modyfikują wybrane metody

---

## Zadanie 3 - Klawiatura Telefonu

### Wzorzec

Obserwator

### Wyjaśnienie

Model trzyma numer telefonu i nie może nic wiedzieć o interfejsie, a dwie części interfejsu mają być od siebie niezależne. Dzięki obserwatorowi model ma po prostu listę słuchaczy (przez wspólny interfejs) i jak wpada nowa cyfra, to ich o tym powiadamia. Klawiatura tylko dorzuca cyfrę do modelu, a druga część interfejsu dostaje powiadomienie i reaguje, bez bezpośredniego powiązania między nimi.

### Zarys kodu

```Java
interface Listener {
    void onDigit(char digit, String number);
}

class PhoneModel {
    private String number = "";
    private List<Listener> listeners = new ArrayList<>();

    public void addListener(Listener l)    { listeners.add(l); }
    public void removeListener(Listener l) { listeners.remove(l); }

    public void addDigit(char digit) {
        
    }
}

class Display implements Listener {
    public void onDigit(char digit, String number) {
        System.out.println(number);
    }
}
```

### Relacje

PhoneModel trzyma listę obiektów Listener i powiadamia je przy zmianie numeru, Display implementuje Listener, a klawiatura wywołuje tylko addDigit na modelu.

---

## Zadanie 4 - Filtr wyszukiwania plików

### Wzorzec

Strategia

### Wyjaśnienie

Biblioteka zawsze przeszukuje katalogi tak samo, ale sposób wybierania plików może się zmieniać i dostarcza go klient. Zamiast wpisywać różne warunki na sztywno w bibliotece, wydzielamy filtrowanie do interfejsu strategii. Klient przekazuje swój obiekt filtra, a biblioteka tylko go odpytuje, czy plik pasuje.

### Zarys kodu

```Java
interface FileFilter {
    boolean accept(File file);
}

class FilterByExt implements FileFilter {
    private String ext;
    FilterByExt(String ext) { this.ext = ext; }
    public boolean accept(File file) { return file.getName().endsWith(ext); }
}

class FilterBySize implements FileFilter {
    private long minSize;
    FilterBySize(long minSize) { this.minSize = minSize; }
    public boolean accept(File file) {  }
}

class FileSearcher {
    public List<File> search(File dir, FileFilter filter) {
        List<File> res = new ArrayList<>();
        for (File f : dir.listFiles()) {
            if (f.isDirectory()) );
            else if (filter.accept(f);
        }
        return res;
    }
}
```

### Relacje

FilterByExt i FilterBySize implementują interfejs FileFilter, FileSearcher przyjmuje FileFilter jako parametr i deleguje do niego decyzję o zaakceptowaniu pliku.

---

## Zadanie 5 - Automat z przekąskami

### Wzorzec

Stan

### Wyjaśnienie

Przyciski w automacie robią zupełnie inne rzeczy w zależności od tego, w jakiej sytuacji automat akurat jest. Gdybyśmy to robili przez ify albo switche w każdej metodzie, to przy dodaniu np. trybu serwisowego trzeba by przerabiać cały kod. Wzorzec Stan zamyka każdy stan w osobnej klasie, a automat tylko przekazuje wywołania do aktualnego stanu.

### Zarys kodu

```Java
interface State {
    void insertCoin(Machine m);
    void select(Machine m);
    void refund(Machine m);
}

class Machine {
    private State state = new IdleState();

    public void setState(State s) { this.state = s; }
    public void insertCoin()      { state.insertCoin(this); }
    public void select()          { state.select(this); }
    public void refund()          { state.refund(this); }
}

class IdleState implements State {
    public void insertCoin(Machine m) { m.setState(new HasMoneyState()); }
    public void select(Machine m)     {  }
    public void refund(Machine m)     {  }
}

class HasMoneyState implements State {
    public void insertCoin(Machine m) {  }
    public void select(Machine m)     { m.setState(new DispensingState()); }
    public void refund(Machine m)     { m.setState(new IdleState()); }
}
```

### Relacje

Machine przechowuje referencję do aktualnego obiektu State i deleguje do niego akcje, konkretne stany (IdleState, HasMoneyState itd.) implementują State i same przełączają stan automatu przez setState.

---

## Zadanie 6 - Program do rysowania z funkcją „cofnij”

### Wzorzec

Polecenie

### Wyjaśnienie

Każdą akcję (rysowanie, przesuwanie, zmiana koloru, usuwanie) zamieniamy w osobny obiekt z metodami execute i undo. Dzięki temu możemy wrzucać wykonane akcje na stos historii, żeby łatwo robić cofnij i ponów, albo spinać je w listy jako makra. Przyciski, menu i skróty klawiszowe wywołują po prostu to samo polecenie bez powielania kodu.

### Zarys kodu

```Java
interface Command {
    void execute();
    void undo();
}

class Canvas {
    public void move(Shape s, int dx, int dy) { }
}

class MoveCmd implements Command {
    private Canvas canvas;
    private Shape shape;
    private int dx, dy;

    MoveCmd(Canvas c, Shape s, int dx, int dy) {
        this.canvas = c; this.shape = s; this.dx = dx; this.dy = dy;
    }
    public void execute() { }
    public void undo()    { }
}

class MacroCmd implements Command {
    private List<Command> cmds;
    MacroCmd(List<Command> cmds) { this.cmds = cmds; }
    public void execute() { for (Command c : cmds) c.execute(); }
    public void undo()    {  }
}

class Manager {
    private Deque<Command> undoStack = new ArrayDeque<>();
    private Deque<Command> redoStack = new ArrayDeque<>();

    public void run(Command c) { c.execute(); undoStack.push(c); redoStack.clear(); }
    public void undo() { if (!undoStack.isEmpty()) { } }
    public void redo() { if (!redoStack.isEmpty() { } }
}
```

### Relacje

MoveCmd i MacroCmd implementują Command, konkretne polecenia trzymają referencję do odbiorcy (Canvas), a Manager operuje tylko na interfejsie Command i zarządza stosami historii.

---

## Zadanie 7 - Zewnętrzny czujnik temperatury

### Wzorzec

Adapter

### Wyjaśnienie

Nasza aplikacja wymaga interfejsu TemperatureSensor z metodą getCelsius(), a zewnętrzna biblioteka daje klasę ThermoReaderX z inną metodą i w innych jednostkach. Nie możemy zmieniać biblioteki i nie chcemy ruszać naszego kodu, więc robimy klasę adaptera, która udaje nasz interfejs, opakowuje ten czujnik i po drodze przelicza jednostki.

### Zarys kodu

```Java
interface TemperatureSensor {
    double getCelsius();
}

class ThermoReaderX {
    public int readFahrenheitTimes10() { return 680; }
}

class SensorAdapter implements TemperatureSensor {
    private ThermoReaderX reader;

    SensorAdapter(ThermoReaderX reader) { this.reader = reader; }

    public double getCelsius() {
        double f = reader.readFahrenheitTimes10() / 10.0;
        return (f - 32.0) * 5.0 / 9.0;
    }
}
```

### Relacje

SensorAdapter implementuje TemperatureSensor i opakowuje obiekt ThermoReaderX, a reszta aplikacji korzysta dalej tylko z TemperatureSensor.

---

## Zadanie 8 - Motywy gry

### Wzorzec

Fabryka abstrakcyjna

### Wyjaśnienie

Mamy całe zestawy powiązanych obiektów (gracz, przeciwnik, broń), które muszą do siebie pasować w ramach jednego motywu. Dzięki fabryce abstrakcyjnej każdy motyw ma swoją fabrykę, więc nie ma opcji, żeby przypadkiem pomieszać rycerza z działem laserowym. Kod budujący poziom dostaje tylko interfejs fabryki, więc dodanie nowego motywu (np. pirackiego) nie wymaga w nim żadnych zmian.

### Zarys kodu

```Java
interface Player {}
interface Enemy  {}
interface Weapon {}

interface ThemeFactory {
    Player createPlayer();
    Enemy  createEnemy();
    Weapon createWeapon();
}

class MedievalFactory implements ThemeFactory {
    public Player createPlayer() { return new Knight(); }
    public Enemy  createEnemy()  { return new Dragon(); }
    public Weapon createWeapon() { return new Sword(); }
}

class SciFiFactory implements ThemeFactory {
    public Player createPlayer() { return new Astronaut(); }
    public Enemy  createEnemy()  { return new Alien(); }
    public Weapon createWeapon() { return new Laser(); }
}

class LevelBuilder {
    public void build(ThemeFactory factory) {
        Player p = factory.createPlayer();
        Enemy  e = factory.createEnemy();
        Weapon w = factory.createWeapon();
    }
}
```

### Relacje

MedievalFactory i SciFiFactory implementują ThemeFactory i tworzą pasujące do siebie obiekty implementujące Player, Enemy i Weapon, a LevelBuilder korzysta wyłącznie z tych interfejsów.