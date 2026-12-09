# パターンの記録と、図の形

型のまとまりが GoF のデザインパターンの形をしているとき、`atlas.json` の
`types.patterns` に書く。書くのは、コードを読んで確かめた形だけにする。当てはまる
ものが無ければ、書かない（`patterns` は無くてよい）。

## 書き方

```json
{ "id": "store-strategy", "kind": "strategy", "boundary": "S",
  "roles": { "Strategy": ["NoteStore"], "ConcreteStrategy": ["SqliteNotes"] } }
```

- `kind` は、下の表の 23 種のどれか。
- `roles` は、役の名前から型の `id` の一覧へ。役の名前は、GoF の本の参加者の名前を
  1 語にしたもの（subsystem classes は `Subsystem`、Colleague classes は `Colleague`）。
- `boundary` は任意。このパターンが形を作っている境界の `id`。
- 役は、境界の `via` / `inside` / `same_side` / `allowed` と別に書く。

## 成り立ちの最低条件

`scripts/check.py` と `scripts/build.py` は、パターンごとに下の表の最低条件を
確かめ、満たさなければ誤りにする。誤りが出たら、パターンを外すか、役を直す。

- 「実装する」は `implement` の参照、「参照する」は種類を問わない参照を指す。役に
  書いた型のあいだに、その参照が 1 本以上あればよい。
- 最低条件に出てくる役は必須で、型を 1 つ以上書く。「A か B」は、どちらかに 1 つ以上
  あればよい。そのほかの役は書かなくてよい。
- 役に入れ子の型を書いたときは、外側の型の参照でも確かめる。
- 境界を通らない参照は、最低条件に入らない。これまでどおり赤として数え、図に出る。

| `kind` | 役（`roles` のキー） | 型紙と置き方 | 成り立ちの最低条件 |
|---|---|---|---|
| `abstract-factory` | AbstractFactory, ConcreteFactory, AbstractProduct, ConcreteProduct, Client | 横木と実装（横木 AbstractFactory、実装 ConcreteFactory、下 ConcreteProduct と AbstractProduct、上 Client） | ConcreteFactory が AbstractFactory を実装する。ConcreteFactory が ConcreteProduct を参照する |
| `builder` | Builder, ConcreteBuilder, Director, Product | 横木と実装（横木 Builder、実装 ConcreteBuilder、上 Director、下 Product） | Director が Builder を参照する |
| `factory-method` | Creator, ConcreteCreator, Product, ConcreteProduct | 横木と実装（横木 Creator、実装 ConcreteCreator、横 Product と ConcreteProduct） | ConcreteCreator が Creator を実装する |
| `prototype` | Prototype, ConcretePrototype, Client | 横木と実装（横木 Prototype、実装 ConcretePrototype、上 Client） | ConcretePrototype が Prototype を実装する |
| `singleton` | Singleton | 中心と放射（中心だけ。二重の枠） | Singleton に書いた型が、ちょうど 1 つ |
| `adapter` | Target, Adapter, Adaptee, Client | 前と奥（前 Adapter、奥 Adaptee、上 Target と Client） | Adapter が Adaptee を参照する |
| `bridge` | Abstraction, RefinedAbstraction, Implementor, ConcreteImplementor | 横木と実装を 2 つ横に並べる（左の横木 Abstraction、実装 RefinedAbstraction。右の横木 Implementor、実装 ConcreteImplementor） | Abstraction が Implementor を参照する。ConcreteImplementor が Implementor を実装する |
| `composite` | Component, Leaf, Composite, Client | 横木と実装（横木 Component、実装 Leaf と Composite、上 Client） | Composite が Component を実装する |
| `decorator` | Component, ConcreteComponent, Decorator, ConcreteDecorator | 連なり（ConcreteDecorator、Decorator、Component、ConcreteComponent の順） | Decorator が Component を実装する |
| `facade` | Facade, Subsystem | 前と奥（前 Facade、奥 Subsystem） | Facade が Subsystem を参照する |
| `flyweight` | Flyweight, ConcreteFlyweight, UnsharedConcreteFlyweight, FlyweightFactory, Client | 中心と放射（中心 FlyweightFactory、周り Flyweight、ConcreteFlyweight、UnsharedConcreteFlyweight、Client） | FlyweightFactory が Flyweight を参照する |
| `proxy` | Subject, Proxy, RealSubject | 前と奥（前 Proxy、奥 RealSubject、上 Subject） | Proxy が RealSubject か Subject を参照する |
| `chain-of-responsibility` | Handler, ConcreteHandler, Client | 連なり（ConcreteHandler を書いた順に並べる。上に Handler と Client） | ConcreteHandler が Handler を実装する |
| `command` | Command, ConcreteCommand, Client, Invoker, Receiver | 横木と実装（横木 Command、実装 ConcreteCommand、上 Invoker と Client、下 Receiver） | Invoker が Command を参照する |
| `interpreter` | AbstractExpression, TerminalExpression, NonterminalExpression, Context, Client | 横木と実装（横木 AbstractExpression、実装 TerminalExpression と NonterminalExpression、上 Context と Client） | TerminalExpression か NonterminalExpression が AbstractExpression を実装する |
| `iterator` | Iterator, ConcreteIterator, Aggregate, ConcreteAggregate | 横木と実装（横木 Iterator、実装 ConcreteIterator、上 Aggregate と ConcreteAggregate） | ConcreteIterator が Iterator を実装する |
| `mediator` | Mediator, ConcreteMediator, Colleague | 中心と放射（中心 ConcreteMediator と Mediator、周り Colleague） | Mediator か ConcreteMediator が、Colleague のそれぞれを参照する |
| `memento` | Memento, Originator, Caretaker | 連なり（Originator、Memento、Caretaker の順） | Originator が Memento を参照する |
| `observer` | Subject, Observer, ConcreteSubject, ConcreteObserver | 中心と放射（中心 Subject と ConcreteSubject、周り Observer と ConcreteObserver） | Subject か ConcreteSubject と Observer か ConcreteObserver のあいだに、どちら向きかの参照がある |
| `state` | Context, State, ConcreteState | 横木と実装（横木 State、実装 ConcreteState、上 Context） | ConcreteState が State を実装する |
| `strategy` | Strategy, ConcreteStrategy, Context | 横木と実装（横木 Strategy、実装 ConcreteStrategy、上 Context） | ConcreteStrategy が Strategy を実装する |
| `template-method` | AbstractClass, ConcreteClass | 横木と実装（横木 AbstractClass、実装 ConcreteClass） | ConcreteClass が AbstractClass を実装する |
| `visitor` | Visitor, ConcreteVisitor, Element, ConcreteElement, ObjectStructure | 横木と実装を 2 つ横に並べる（左の横木 Visitor、実装 ConcreteVisitor。右の横木 Element、実装 ConcreteElement。上 ObjectStructure） | ConcreteVisitor が Visitor を実装する |

23 種とも、型紙の形に並ぶ。役の名前は、型の箱と、型を押したときの右の欄に出る。

## 境界との照らし合わせ

`boundary` を書いたとき、型紙が「前と奥」「横木と実装」の種類（`adapter`、`proxy`、
`bridge`、`visitor` を除く）は、役と境界の食い違いも誤りになる。

- 「前」「横木」の役の型は、その境界の `via` に入っていること。
- 「奥」「実装」の役の型は、その境界の `inside` か `same_side` に入っていること
  （型の `id` が一覧にあるか、宣言のファイルがそのディレクトリの下にあること）。

そのほかの種類では、`boundary` は置き場所を決めるだけになる。

## 型紙

| 型紙 | 形 |
|---|---|
| 前と奥 | 前に立つ型を上、隠れる型を下に置く |
| 横木と実装 | 抽象の型を横長の横木にして、実装を同じ大きさで下に並べる |
| 中心と放射 | 中心の型を真ん中に置き、相手を周りに置く |
| 連なり | 型を横 1 列に並べる |

型紙が決めるのは位置だけで、線は足さない。図に出る線は、`refs` にある参照だけ。
型紙の名前は図に出ない。図に出るのは、パターンの名前と役の名前。
