// ============================================================================
//  AbandonedLand.m  ——  《遗弃之地》
//  中式民俗恐怖 · 横版策略塔防 + 符咒卡牌 + 天书技能 + 鬼店养成
//  单文件原生 iOS 实现：Objective-C + SpriteKit（纯代码绘制，无图片资源）
//  编译：clang -target arm64-apple-ios13.0 -fobjc-arc ... -o AbandonedLand
// ============================================================================

#import <UIKit/UIKit.h>
#import <SpriteKit/SpriteKit.h>

// ============================================================================
//  常量（数值集中管理）
// ============================================================================
static const NSInteger kMaxStage      = 6;     // 总关卡数
static const NSInteger kHandMax       = 4;     // 手牌上限
static const NSInteger kUpgradeMax    = 8;     // 鬼店单项最高等级
static const CGFloat   kBaseLineX     = 100.0; // 左侧底线（敌人越界扣生命）
static const CGFloat   kCardSpacing   = 86.0;  // 手牌间距
static const CGFloat   kCardY         = 74.0;  // 手牌高度位置
static const NSInteger kTianshuBase   = 45;    // 天书基础伤害
static const NSInteger kEnergyPerKill = 6;     // 击杀获得能量
static const CGFloat   kEnergyRegen   = 3.0;   // 每秒被动能量
static NSString *const kSaveKey       = @"al_save";

// 符咒类型
typedef NS_ENUM(NSInteger, CardType) {
    CardTypeFire = 0,   // 火符：单体高伤
    CardTypeWater,      // 水符：中伤 + 减速
    CardTypeThunder,    // 雷符：全体伤害（点击立即释放）
    CardTypeSpirit,     // 灵符：回复生命（点击立即释放）
    CardTypeCount
};

// 符咒配置表
static NSDictionary *CardInfo(CardType t) {
    switch (t) {
        case CardTypeFire:
            return @{@"ch": @"火", @"sub": @"伤害14", @"dmg": @14,
                     @"color": (id)[SKColor colorWithRed:0.85 green:0.30 blue:0.15 alpha:1],
                     @"instant": @NO};
        case CardTypeWater:
            return @{@"ch": @"水", @"sub": @"伤害8·减速", @"dmg": @8,
                     @"color": (id)[SKColor colorWithRed:0.25 green:0.55 blue:0.90 alpha:1],
                     @"instant": @NO};
        case CardTypeThunder:
            return @{@"ch": @"雷", @"sub": @"全体伤害7", @"dmg": @7,
                     @"color": (id)[SKColor colorWithRed:0.70 green:0.45 blue:0.95 alpha:1],
                     @"instant": @YES};
        case CardTypeSpirit:
            return @{@"ch": @"灵", @"sub": @"回复3点命", @"dmg": @0,
                     @"color": (id)[SKColor colorWithRed:0.35 green:0.80 blue:0.50 alpha:1],
                     @"instant": @YES};
        default:
            return nil;
    }
}

// 敌人配置：0 傀儡 / 1 僵尸 / 2 恶魂
static NSDictionary *EnemyInfo(NSInteger t) {
    if (t == 0) return @{@"ch": @"傀", @"hpm": @1.0, @"spm": @1.0,
                         @"color": (id)[SKColor colorWithRed:0.42 green:0.30 blue:0.20 alpha:1]};
    if (t == 1) return @{@"ch": @"尸", @"hpm": @0.7, @"spm": @1.4,
                         @"color": (id)[SKColor colorWithRed:0.50 green:0.52 blue:0.46 alpha:1]};
    return @{@"ch": @"魂", @"hpm": @1.7, @"spm": @0.65,
            @"color": (id)[SKColor colorWithRed:0.33 green:0.28 blue:0.50 alpha:1]};
}

// 鬼店配置
static NSString *ShopKey(NSInteger i)       { return i == 0 ? @"dmg" : (i == 1 ? @"energy" : @"life"); }
static NSString *ShopName(NSInteger i)      { return i == 0 ? @"朱砂符胆" : (i == 1 ? @"灵玉能量" : @"续命仙缘"); }
static NSString *ShopDesc(NSInteger i)      { return i == 0 ? @"符咒伤害 +15%/级" : (i == 1 ? @"能量上限+20，天书更强" : @"生命上限 +2"); }
static NSInteger ShopBasePrice(NSInteger i) { return i == 0 ? 50 : (i == 1 ? 40 : 60); }

// ============================================================================
//  存档工具（NSUserDefaults + NSJSONSerialization）
// ============================================================================
static NSDictionary *ALLoadSave(void) {
    id obj = [[NSUserDefaults standardUserDefaults] objectForKey:kSaveKey];
    if ([obj isKindOfClass:[NSDictionary class]]) return obj;
    return nil;
}

static void ALSaveDict(NSDictionary *d) {
    NSData *j = [NSJSONSerialization dataWithJSONObject:d options:0 error:nil];
    if (!j) return;
    id back = [NSJSONSerialization JSONObjectWithData:j options:0 error:nil];
    [[NSUserDefaults standardUserDefaults] setObject:back forKey:kSaveKey];
}

// ============================================================================
//  敌人节点
// ============================================================================
@interface EnemyNode : SKNode
@property (nonatomic, assign) NSInteger hp;
@property (nonatomic, assign) NSInteger maxHp;
@property (nonatomic, assign) CGFloat moveSpeed;
@property (nonatomic, assign) CGFloat slowTimer;   // >0 表示被水符减速
@property (nonatomic, strong) SKShapeNode *body;
@property (nonatomic, strong) SKColor *baseColor;
@property (nonatomic, strong) SKShapeNode *hpFill;
@end

@implementation EnemyNode
@end

// ============================================================================
//  符咒卡牌节点
// ============================================================================
@interface CardNode : SKNode
@property (nonatomic, assign) CardType type;
@property (nonatomic, strong) SKShapeNode *bg;
@end

@implementation CardNode
@end

// ============================================================================
//  主场景：标题 / 战斗 / 鬼店 / 结算 四种模式
// ============================================================================
@interface GameScene : SKScene
@property (nonatomic, assign) NSInteger mode;        // 0标题 1战斗 2鬼店 3结算
@property (nonatomic, assign) NSInteger resultWin;

// 局外养成资源（持久化）
@property (nonatomic, assign) NSInteger coins;       // 铜钱
@property (nonatomic, assign) NSInteger materials;   // 材料
@property (nonatomic, assign) NSInteger unlocked;    // 已解锁关卡
@property (nonatomic, strong) NSMutableDictionary *upgrades; // dmg/energy/life 等级
@property (nonatomic, copy) NSString *roleName;                 // 角色名（可修改，非写死）
@property (nonatomic, copy) void(^onRenameRequest)(void);       // 请求改名（VC 弹输入框）

// 战斗状态
@property (nonatomic, assign) NSInteger stageIdx;    // 当前战斗关卡
@property (nonatomic, assign) NSInteger lastCleared; // 最近通关关卡
@property (nonatomic, assign) NSInteger life;
@property (nonatomic, assign) CGFloat energy;
@property (nonatomic, assign) CGFloat energyAcc;
@property (nonatomic, assign) NSInteger wave, totalWaves, perWave, toSpawn;
@property (nonatomic, assign) CGFloat spawnTimer, spawnInterval, wavePause;

// 节点引用
@property (nonatomic, strong) NSMutableArray *enemies;
@property (nonatomic, strong) NSMutableArray *hand;
@property (nonatomic, strong) CardNode *selectedCard;
@property (nonatomic, strong) SKLabelNode *lifeLabel, *stageLabel, *waveLabel;
@property (nonatomic, strong) SKLabelNode *coinLabel, *matLabel, *energyLabel, *msgLabel;
@property (nonatomic, strong) SKShapeNode *energyFill, *tianshuBg;
@end

@implementation GameScene

// ---------------------------------------------------------------------------
// 初始化 & 存档
// ---------------------------------------------------------------------------
- (instancetype)initWithSize:(CGSize)size {
    self = [super initWithSize:size];
    if (self) {
        self.mode = 0;
        self.enemies = [NSMutableArray array];
        self.hand = [NSMutableArray array];
        self.upgrades = [NSMutableDictionary dictionary];
        self.roleName = @"修法者";
        NSDictionary *sv = ALLoadSave();
        if (sv) {
            self.coins     = [sv[@"coins"] integerValue];
            self.materials = [sv[@"materials"] integerValue];
            self.unlocked  = [sv[@"stage"] integerValue];
            id up = sv[@"upgrades"];
            if ([up isKindOfClass:[NSDictionary class]]) {
                self.upgrades = [NSMutableDictionary dictionaryWithDictionary:up];
            }
            id rn = sv[@"roleName"];
            if ([rn isKindOfClass:[NSString class]] && [rn length]) self.roleName = rn;
        }
        if (self.unlocked < 1 || self.unlocked > kMaxStage) self.unlocked = 1;
        self.stageIdx = self.unlocked;
        self.energy = 0;
    }
    return self;
}

- (void)didMoveToView:(SKView *)view {
    [self setupTitle];
}

- (void)saveGame {
    ALSaveDict(@{@"coins": @(self.coins),
                 @"materials": @(self.materials),
                 @"stage": @(self.unlocked),
                 @"roleName": self.roleName.length ? self.roleName : @"修法者",
                 @"upgrades": [self.upgrades copy]});
}

- (void)applyRoleName:(NSString *)n {
    self.roleName = (n.length ? n : @"修法者");
    [self saveGame];
    if (self.mode == 0) [self setupTitle];
}

- (NSInteger)upLevel:(NSString *)key {
    return [self.upgrades[key] integerValue];
}

// 由鬼店等级派生的属性
- (CGFloat)dmgMult   { return 1.0 + 0.15 * [self upLevel:@"dmg"]; }
- (NSInteger)maxEnergy { return 100 + 20 * [self upLevel:@"energy"]; }
- (NSInteger)maxLife   { return 10 + 2 * [self upLevel:@"life"]; }

// ---------------------------------------------------------------------------
// 场景清理与背景
// ---------------------------------------------------------------------------
- (void)clearAll {
    [self removeAllChildren];
    [self.enemies removeAllObjects];
    [self.hand removeAllObjects];
    self.selectedCard = nil;
    self.lifeLabel = self.stageLabel = self.waveLabel = nil;
    self.coinLabel = self.matLabel = self.energyLabel = self.msgLabel = nil;
    self.energyFill = nil;
    self.tianshuBg = nil;
}

- (void)addMountainCenterX:(CGFloat)cx baseY:(CGFloat)by w:(CGFloat)w h:(CGFloat)h color:(SKColor *)c {
    CGMutablePathRef p = CGPathCreateMutable();
    CGPathMoveToPoint(p, NULL, cx - w / 2, by);
    CGPathAddLineToPoint(p, NULL, cx, by + h);
    CGPathAddLineToPoint(p, NULL, cx + w / 2, by);
    CGPathCloseSubpath(p);
    SKShapeNode *m = [SKShapeNode shapeNodeWithPath:p];
    CGPathRelease(p);
    m.fillColor = c;
    [self addChild:m];
}

- (void)buildBackground {
    CGFloat w = self.size.width, h = self.size.height;
    // 夜空
    SKShapeNode *bg = [SKShapeNode shapeNodeWithRect:self.frame];
    bg.fillColor = [SKColor colorWithRed:0.05 green:0.05 blue:0.08 alpha:1];
    [self addChild:bg];
    // 冷月
    SKShapeNode *moon = [SKShapeNode shapeNodeWithCircleOfRadius:34];
    moon.position = CGPointMake(w - 90, h - 110);
    moon.fillColor = [SKColor colorWithRed:0.72 green:0.70 blue:0.58 alpha:0.75];
    [self addChild:moon];
    // 远山剪影
    [self addMountainCenterX:w * 0.20 baseY:120 w:340 h:170 color:[SKColor colorWithRed:0.08 green:0.08 blue:0.12 alpha:1]];
    [self addMountainCenterX:w * 0.55 baseY:120 w:420 h:220 color:[SKColor colorWithRed:0.07 green:0.07 blue:0.10 alpha:1]];
    [self addMountainCenterX:w * 0.90 baseY:120 w:300 h:140 color:[SKColor colorWithRed:0.09 green:0.08 blue:0.13 alpha:1]];
    // 地面
    SKShapeNode *ground = [SKShapeNode shapeNodeWithRect:CGRectMake(0, 0, w, 120)];
    ground.fillColor = [SKColor colorWithRed:0.08 green:0.07 blue:0.10 alpha:1];
    [self addChild:ground];
    // 左侧底线
    SKShapeNode *line = [SKShapeNode shapeNodeWithRect:CGRectMake(kBaseLineX - 1, 0, 2, h)];
    line.fillColor = [SKColor colorWithRed:0.60 green:0.15 blue:0.15 alpha:0.65];
    [self addChild:line];
    SKLabelNode *ll = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    ll.text = @"底线";
    ll.fontSize = 11;
    ll.fontColor = [SKColor colorWithRed:0.7 green:0.3 blue:0.3 alpha:0.9];
    ll.position = CGPointMake(kBaseLineX, 126);
    [self addChild:ll];
}

// ---------------------------------------------------------------------------
// 按钮工厂
// ---------------------------------------------------------------------------
- (SKNode *)makeButtonWithName:(NSString *)name text:(NSString *)text
                             x:(CGFloat)x y:(CGFloat)y w:(CGFloat)w
                         color:(SKColor *)color fontSize:(CGFloat)fs {
    SKNode *n = [[SKNode alloc] init];
    n.name = name;
    n.position = CGPointMake(x, y);
    n.zPosition = 35;
    SKShapeNode *bg = [SKShapeNode shapeNodeWithRect:CGRectMake(-w / 2, -22, w, 44) cornerRadius:10];
    bg.fillColor = color;
    bg.strokeColor = [SKColor colorWithWhite:0.75 alpha:0.8];
    bg.lineWidth = 1;
    [n addChild:bg];
    SKLabelNode *l = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    l.text = text;
    l.fontSize = fs;
    l.fontColor = [SKColor whiteColor];
    [n addChild:l];
    [self addChild:n];
    return n;
}

// ---------------------------------------------------------------------------
// 标题界面
// ---------------------------------------------------------------------------
- (void)setupTitle {
    self.mode = 0;
    [self clearAll];
    [self buildBackground];
    CGFloat w = self.size.width, h = self.size.height;

    SKLabelNode *title = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    title.text = @"遗 弃 之 地";
    title.fontSize = 42;
    title.fontColor = [SKColor colorWithRed:0.82 green:0.76 blue:0.62 alpha:1];
    title.position = CGPointMake(w / 2, h * 0.68);
    [self addChild:title];

    SKLabelNode *sub = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    sub.text = @"中式民俗恐怖 · 横版策略塔防";
    sub.fontSize = 15;
    sub.fontColor = [SKColor colorWithWhite:0.55 alpha:1];
    sub.position = CGPointMake(w / 2, h * 0.61);
    [self addChild:sub];

    SKLabelNode *flavor = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    flavor.text = @"傀儡夜行，符咒镇魂；聚元素之息，启天书之力。";
    flavor.fontSize = 12;
    flavor.fontColor = [SKColor colorWithWhite:0.40 alpha:1];
    flavor.position = CGPointMake(w / 2, h * 0.55);
    [self addChild:flavor];

    SKLabelNode *role = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    role.text = [NSString stringWithFormat:@"修法者「%@」", self.roleName.length ? self.roleName : @"修法者"];
    role.fontSize = 16;
    role.fontColor = [SKColor colorWithRed:0.78 green:0.72 blue:0.55 alpha:1];
    role.position = CGPointMake(w / 2, h * 0.49);
    [self addChild:role];

    [self makeButtonWithName:@"btn_new" text:@"新的旅程" x:w / 2 y:h * 0.42 w:200
                       color:[SKColor colorWithRed:0.35 green:0.12 blue:0.12 alpha:1] fontSize:18];
    [self makeButtonWithName:@"btn_rename" text:@"改名" x:w / 2 y:h * 0.24 w:120
                       color:[SKColor colorWithRed:0.20 green:0.20 blue:0.22 alpha:1] fontSize:14];
    [self makeButtonWithName:@"btn_continue"
                        text:[NSString stringWithFormat:@"继续旅程 · 第 %ld 关", (long)self.unlocked]
                        x:w / 2 y:h * 0.32 w:200
                       color:[SKColor colorWithRed:0.12 green:0.14 blue:0.25 alpha:1] fontSize:16];

    SKLabelNode *tip = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    tip.text = @"进度自动保存于本地（NSUserDefaults）";
    tip.fontSize = 10;
    tip.fontColor = [SKColor colorWithWhite:0.35 alpha:1];
    tip.position = CGPointMake(w / 2, 40);
    [self addChild:tip];
}

// ---------------------------------------------------------------------------
// 战斗初始化
// ---------------------------------------------------------------------------
- (void)newGame {
    self.coins = 0;
    self.materials = 0;
    self.unlocked = 1;
    [self.upgrades removeAllObjects];
    [self saveGame];
    [self startBattleWithStage:1];
}

- (void)startBattleWithStage:(NSInteger)s {
    self.stageIdx = s;
    self.mode = 1;
    [self clearAll];
    [self buildBackground];

    self.life = [self maxLife];
    self.energy = 0;
    self.energyAcc = 0;
    self.totalWaves = 2 + s;              // 关卡越高波次越多
    self.perWave = 3 + s;                 // 每波敌人数量
    self.wave = 1;
    self.toSpawn = self.perWave;
    self.spawnInterval = MAX(0.8, 1.5 - 0.08 * s);
    self.spawnTimer = 1.0;
    self.wavePause = 0;

    [self buildHUD];
    [self buildTianshu];
    for (NSInteger i = 0; i < kHandMax; i++) {
        CardType t = (CardType)arc4random_uniform((uint32_t)CardTypeCount);
        CardNode *c = [self makeCardOfType:t];
        [self.hand addObject:c];
        [self addChild:c];
    }
    [self relayoutHand];
    [self refreshHUD];
}

// ---------------------------------------------------------------------------
// HUD
// ---------------------------------------------------------------------------
- (SKLabelNode *)topLabel:(NSString *)s x:(CGFloat)x y:(CGFloat)y {
    SKLabelNode *l = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    l.text = s;
    l.fontSize = 15;
    l.fontColor = [SKColor colorWithWhite:0.85 alpha:1];
    l.horizontalAlignmentMode = SKLabelHorizontalAlignmentModeLeft;
    l.position = CGPointMake(x, y);
    l.zPosition = 28;
    [self addChild:l];
    return l;
}

- (void)buildHUD {
    CGFloat w = self.size.width, h = self.size.height;
    SKShapeNode *top = [SKShapeNode shapeNodeWithRect:CGRectMake(0, h - 84, w, 84)];
    top.fillColor = [SKColor colorWithWhite:0 alpha:0.55];
    top.zPosition = 25;
    [self addChild:top];

    self.lifeLabel  = [self topLabel:@"命" x:14  y:h - 26];
    self.stageLabel = [self topLabel:@"关" x:120 y:h - 26];
    self.waveLabel  = [self topLabel:@"波" x:230 y:h - 26];
    self.coinLabel  = [self topLabel:@"钱" x:14  y:h - 56];
    self.matLabel   = [self topLabel:@"材" x:120 y:h - 56];

    // 能量条
    SKShapeNode *ebg = [SKShapeNode shapeNodeWithRect:CGRectMake(190, h - 62, 150, 14)];
    ebg.fillColor = [SKColor colorWithRed:0.15 green:0.10 blue:0.22 alpha:1];
    ebg.strokeColor = [SKColor colorWithWhite:0.4 alpha:1];
    ebg.lineWidth = 1;
    ebg.zPosition = 26;
    [self addChild:ebg];

    self.energyFill = [SKShapeNode shapeNodeWithRect:CGRectMake(0, -7, 150, 14)];
    self.energyFill.position = CGPointMake(265, h - 55);   // 条左缘190，宽150
    self.energyFill.fillColor = [SKColor colorWithRed:0.30 green:0.75 blue:0.85 alpha:1];
    self.energyFill.zPosition = 26;
    self.energyFill.xScale = 0.001;
    [self addChild:self.energyFill];

    self.energyLabel = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    self.energyLabel.text = @"能量";
    self.energyLabel.fontSize = 10;
    self.energyLabel.fontColor = [SKColor colorWithWhite:0.9 alpha:1];
    self.energyLabel.position = CGPointMake(265, h - 78);
    self.energyLabel.zPosition = 28;
    [self addChild:self.energyLabel];

    // 提示消息
    self.msgLabel = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    self.msgLabel.text = @"";
    self.msgLabel.fontSize = 16;
    self.msgLabel.fontColor = [SKColor colorWithRed:0.95 green:0.85 blue:0.5 alpha:1];
    self.msgLabel.position = CGPointMake(w / 2, h - 110);
    self.msgLabel.zPosition = 40;
    [self addChild:self.msgLabel];

    // 操作提示
    SKLabelNode *hint = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    hint.text = @"选中符咒 → 点击敌人出牌（雷/灵点击即放）";
    hint.fontSize = 11;
    hint.fontColor = [SKColor colorWithWhite:0.45 alpha:1];
    hint.position = CGPointMake(w / 2, 138);
    hint.zPosition = 20;
    [self addChild:hint];
}

- (void)refreshHUD {
    self.lifeLabel.text  = [NSString stringWithFormat:@"命 %ld/%ld", (long)self.life, (long)[self maxLife]];
    self.stageLabel.text = [NSString stringWithFormat:@"第 %ld 关", (long)self.stageIdx];
    self.waveLabel.text  = [NSString stringWithFormat:@"波 %ld/%ld", (long)self.wave, (long)self.totalWaves];
    self.coinLabel.text  = [NSString stringWithFormat:@"钱 %ld", (long)self.coins];
    self.matLabel.text   = [NSString stringWithFormat:@"材 %ld", (long)self.materials];
    self.energyLabel.text = [NSString stringWithFormat:@"能量 %ld/%ld", (long)self.energy, (long)[self maxEnergy]];
}

- (void)showMsg:(NSString *)s {
    if (self.msgLabel) {
        [self.msgLabel removeAllActions];
        self.msgLabel.text = s;
        self.msgLabel.alpha = 1;
        [self.msgLabel runAction:[SKAction sequence:@[
            [SKAction waitForDuration:1.2],
            [SKAction fadeAlphaTo:0 duration:0.4]
        ]]];
        return;
    }
    // 非战斗模式（鬼店/结算）：临时浮动消息
    SKLabelNode *l = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    l.text = s;
    l.fontSize = 16;
    l.fontColor = [SKColor colorWithRed:0.95 green:0.85 blue:0.5 alpha:1];
    l.position = CGPointMake(self.size.width / 2, self.size.height - 130);
    l.zPosition = 40;
    [self addChild:l];
    [l runAction:[SKAction sequence:@[
        [SKAction waitForDuration:1.2],
        [SKAction fadeAlphaTo:0 duration:0.4],
        [SKAction removeFromParent]
    ]]];
}

// ---------------------------------------------------------------------------
// 天书按钮
// ---------------------------------------------------------------------------
- (void)buildTianshu {
    CGFloat w = self.size.width, h = self.size.height;
    SKNode *n = [[SKNode alloc] init];
    n.name = @"btn_tianshu";
    n.position = CGPointMake(w - 58, h * 0.40);
    n.zPosition = 22;
    SKShapeNode *c = [SKShapeNode shapeNodeWithCircleOfRadius:30];
    c.fillColor = [SKColor colorWithRed:0.15 green:0.13 blue:0.22 alpha:1];
    c.strokeColor = [SKColor colorWithRed:0.65 green:0.55 blue:0.30 alpha:1];
    c.lineWidth = 2;
    [n addChild:c];
    self.tianshuBg = c;
    SKLabelNode *l = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    l.text = @"天书";
    l.fontSize = 16;
    l.fontColor = [SKColor colorWithRed:0.90 green:0.85 blue:0.70 alpha:1];
    [n addChild:l];
    [self addChild:n];

    SKLabelNode *tip = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    tip.text = @"能量满可释放";
    tip.fontSize = 10;
    tip.fontColor = [SKColor colorWithWhite:0.45 alpha:1];
    tip.position = CGPointMake(w - 58, h * 0.40 - 44);
    [self addChild:tip];
}

- (void)castTianshu {
    if (self.energy < [self maxEnergy]) {
        [self showMsg:@"元素能量不足…"];
        return;
    }
    self.energy = 0;
    NSInteger dmg = (NSInteger)(kTianshuBase * [self dmgMult]);
    for (EnemyNode *e in [self.enemies copy]) {
        [self damageEnemy:e amount:dmg];
    }
    // 天雷全屏闪光
    SKShapeNode *f = [SKShapeNode shapeNodeWithRect:self.frame];
    f.fillColor = [SKColor colorWithRed:0.90 green:0.90 blue:1.0 alpha:0.45];
    f.zPosition = 60;
    [self addChild:f];
    [f runAction:[SKAction sequence:@[
        [SKAction fadeAlphaTo:0 duration:0.5],
        [SKAction removeFromParent]
    ]]];
    [self showMsg:@"天书·万法归寂！"];
    [self refreshHUD];
}

// ---------------------------------------------------------------------------
// 敌人生成与伤害
// ---------------------------------------------------------------------------
- (void)spawnEnemy {
    NSInteger t = (NSInteger)arc4random_uniform(3);
    NSDictionary *info = EnemyInfo(t);
    CGFloat hpm = [info[@"hpm"] doubleValue];
    CGFloat spm = [info[@"spm"] doubleValue];

    EnemyNode *e = [[EnemyNode alloc] init];
    NSInteger hp = (NSInteger)((14.0 + 8.0 * self.stageIdx) * hpm * (1.0 + 0.12 * (self.wave - 1)));
    e.maxHp = hp;
    e.hp = hp;
    e.moveSpeed = (26.0 + 3.0 * self.stageIdx) * spm;
    e.baseColor = info[@"color"];

    SKShapeNode *body;
    if (t == 2) {
        body = [SKShapeNode shapeNodeWithCircleOfRadius:20];   // 恶魂：圆形剪影
    } else {
        body = [SKShapeNode shapeNodeWithRect:CGRectMake(-18, -25, 36, 50)]; // 傀儡/僵尸：方块剪影
    }
    body.fillColor = e.baseColor;
    body.strokeColor = [SKColor colorWithWhite:0 alpha:0.6];
    body.lineWidth = 1;
    [e addChild:body];
    e.body = body;

    SKLabelNode *ch = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    ch.text = info[@"ch"];
    ch.fontSize = 20;
    ch.fontColor = [SKColor colorWithWhite:0.85 alpha:1];
    [e addChild:ch];

    // 血条
    SKShapeNode *hbg = [SKShapeNode shapeNodeWithRect:CGRectMake(-22, 32, 44, 5)];
    hbg.fillColor = [SKColor colorWithRed:0.40 green:0.10 blue:0.10 alpha:1];
    [e addChild:hbg];
    SKShapeNode *hfill = [SKShapeNode shapeNodeWithRect:CGRectMake(0, -2.5, 44, 5)];
    hfill.position = CGPointMake(0, 34.5);   // 左缘对齐 -22（中心锚点，随 xScale 调整位置）
    hfill.fillColor = [SKColor colorWithRed:0.75 green:0.20 blue:0.20 alpha:1];
    [e addChild:hfill];
    e.hpFill = hfill;

    // 三条横版路线
    CGFloat lanes[3] = {140, 205, 270};
    CGFloat y = lanes[arc4random_uniform(3)] + (CGFloat)arc4random_uniform(41) - 20.0;
    y = MIN(y, self.size.height - 200);
    y = MAX(y, 130);
    e.position = CGPointMake(self.size.width + 30, y);
    e.zPosition = 10;
    [self addChild:e];
    [self.enemies addObject:e];
}

- (void)damageEnemy:(EnemyNode *)e amount:(NSInteger)d {
    if (e.hp <= 0) return;
    e.hp -= d;
    [self floatText:[NSString stringWithFormat:@"-%ld", (long)d]
           atPoint:e.position
           color:[SKColor colorWithRed:1.0 green:0.80 blue:0.40 alpha:1]];
    CGFloat hs = MAX(0.001, (CGFloat)e.hp / (CGFloat)e.maxHp);
    e.hpFill.xScale = hs;
    CGPoint fp = e.hpFill.position;
    fp.x = -22 + 22 * hs;
    e.hpFill.position = fp;
    if (e.hp <= 0) {
        [self.enemies removeObject:e];
        [e removeFromParent];
        self.energy = MIN((CGFloat)[self maxEnergy], self.energy + kEnergyPerKill);
        [self refreshHUD];
    }
}

- (void)floatText:(NSString *)s atPoint:(CGPoint)p color:(SKColor *)c {
    SKLabelNode *l = [SKLabelNode labelNodeWithFontNamed:@"Helvetica-Bold"];
    l.text = s;
    l.fontSize = 15;
    l.fontColor = c;
    l.position = p;
    l.zPosition = 50;
    [self addChild:l];
    [l runAction:[SKAction sequence:@[
        [SKAction moveByX:0 y:30 duration:0.5],
        [SKAction fadeAlphaTo:0 duration:0.3],
        [SKAction removeFromParent]
    ]]];
}

// ---------------------------------------------------------------------------
// 手牌
// ---------------------------------------------------------------------------
- (CardNode *)makeCardOfType:(CardType)t {
    CardNode *c = [[CardNode alloc] init];
    c.type = t;
    NSDictionary *info = CardInfo(t);
    SKColor *col = info[@"color"];
    SKShapeNode *bg = [SKShapeNode shapeNodeWithRect:CGRectMake(-37, -52, 74, 104) cornerRadius:10];
    bg.fillColor = [SKColor colorWithRed:0.10 green:0.10 blue:0.13 alpha:1];
    bg.strokeColor = col;
    bg.lineWidth = 2;
    [c addChild:bg];
    c.bg = bg;
    SKLabelNode *ch = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    ch.text = info[@"ch"];
    ch.fontSize = 34;
    ch.fontColor = col;
    ch.position = CGPointMake(0, 8);
    [c addChild:ch];
    SKLabelNode *sub = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    sub.text = info[@"sub"];
    sub.fontSize = 11;
    sub.fontColor = [SKColor colorWithWhite:0.65 alpha:1];
    sub.position = CGPointMake(0, -38);
    [c addChild:sub];
    c.zPosition = 20;
    return c;
}

- (void)relayoutHand {
    CGFloat total = kCardSpacing * ((CGFloat)self.hand.count - 1.0);
    CGFloat startX = self.size.width / 2 - total / 2;
    for (NSInteger i = 0; i < (NSInteger)self.hand.count; i++) {
        CardNode *c = self.hand[(NSUInteger)i];
        CGFloat yy = (c == self.selectedCard) ? (kCardY + 14) : kCardY;
        c.position = CGPointMake(startX + i * kCardSpacing, yy);
    }
}

- (void)selectCard:(CardNode *)c {
    if (self.selectedCard && self.selectedCard != c) {
        [self restoreCard:self.selectedCard];
    }
    self.selectedCard = c;
    c.bg.lineWidth = 3;
    c.bg.strokeColor = [SKColor colorWithRed:1.0 green:0.85 blue:0.50 alpha:1];
    [self relayoutHand];
}

- (void)restoreCard:(CardNode *)c {
    c.bg.lineWidth = 2;
    c.bg.strokeColor = CardInfo(c.type)[@"color"];
}

- (void)deselectCard {
    if (self.selectedCard) {
        [self restoreCard:self.selectedCard];
        self.selectedCard = nil;
        [self relayoutHand];
    }
}

- (void)removeCard:(CardNode *)c {
    [self.hand removeObject:c];
    [c removeFromParent];
    if (self.selectedCard == c) self.selectedCard = nil;
    [self relayoutHand];
}

- (void)drawNewCard {
    if ((NSInteger)self.hand.count >= kHandMax) return;
    CardType t = (CardType)arc4random_uniform((uint32_t)CardTypeCount);
    CardNode *c = [self makeCardOfType:t];
    [self.hand addObject:c];
    [self addChild:c];
    [self relayoutHand];
}

- (void)playOnEnemy:(EnemyNode *)e withCard:(CardNode *)c {
    NSDictionary *info = CardInfo(c.type);
    NSInteger dmg = (NSInteger)([info[@"dmg"] integerValue] * [self dmgMult]);
    if (c.type == CardTypeWater) e.slowTimer = 3.0;   // 水符减速
    [self removeCard:c];
    [self drawNewCard];
    [self damageEnemy:e amount:dmg];
}

- (void)playInstant:(CardNode *)c {
    if (c.type == CardTypeThunder) {
        NSDictionary *tinfo = CardInfo(c.type);
        NSInteger dmg = (NSInteger)([tinfo[@"dmg"] integerValue] * [self dmgMult]);
        for (EnemyNode *e in [self.enemies copy]) {
            [self damageEnemy:e amount:dmg];
        }
        [self showMsg:@"雷符·惊蛰！"];
    } else if (c.type == CardTypeSpirit) {
        self.life = MIN([self maxLife], self.life + 3);
        [self showMsg:@"灵符回春 +3"];
        [self refreshHUD];
    }
    [self removeCard:c];
    [self drawNewCard];
}

// ---------------------------------------------------------------------------
// 胜负结算
// ---------------------------------------------------------------------------
- (void)victory {
    self.resultWin = 1;
    self.lastCleared = self.stageIdx;
    NSInteger c = 20 + 10 * self.stageIdx;
    NSInteger m = self.stageIdx;
    self.coins += c;
    self.materials += m;
    if (self.stageIdx < kMaxStage && self.unlocked < self.stageIdx + 1) {
        self.unlocked = self.stageIdx + 1;
    }
    [self saveGame];
    self.mode = 3;
    [self showResult];
}

- (void)defeat {
    self.resultWin = 0;
    self.mode = 3;
    [self showResult];
}

- (void)showResult {
    [self clearAll];
    [self buildBackground];
    CGFloat w = self.size.width, h = self.size.height;

    SKLabelNode *big = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    big.fontSize = 30;
    big.position = CGPointMake(w / 2, h * 0.70);
    if (self.resultWin) {
        big.text = @"— 此关已破 —";
        big.fontColor = [SKColor colorWithRed:0.90 green:0.80 blue:0.45 alpha:1];
        SKLabelNode *rw = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
        rw.text = [NSString stringWithFormat:@"缴获 +%ld 铜钱  +%ld 材料",
                   (long)(20 + 10 * self.lastCleared), (long)self.lastCleared];
        rw.fontSize = 15;
        rw.fontColor = [SKColor colorWithWhite:0.75 alpha:1];
        rw.position = CGPointMake(w / 2, h * 0.62);
        [self addChild:rw];
        if (self.lastCleared < kMaxStage) {
            [self makeButtonWithName:@"btn_next"
                                text:[NSString stringWithFormat:@"下一关 · 第 %ld 关", (long)(self.lastCleared + 1)]
                                x:w / 2 y:h * 0.50 w:220
                               color:[SKColor colorWithRed:0.15 green:0.25 blue:0.15 alpha:1] fontSize:16];
        } else {
            SKLabelNode *end = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
            end.text = @"六关尽破，遗弃之地重归寂静。";
            end.fontSize = 14;
            end.fontColor = [SKColor colorWithRed:0.85 green:0.75 blue:0.5 alpha:1];
            end.position = CGPointMake(w / 2, h * 0.50);
            [self addChild:end];
        }
        [self makeButtonWithName:@"btn_retry" text:@"再战本关" x:w / 2 y:h * 0.40 w:220
                           color:[SKColor colorWithRed:0.20 green:0.16 blue:0.10 alpha:1] fontSize:16];
    } else {
        big.text = @"— 魂归遗弃之地 —";
        big.fontColor = [SKColor colorWithRed:0.75 green:0.25 blue:0.25 alpha:1];
        SKLabelNode *fl = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
        fl.text = @"底线已被突破……整顿符咒，再来一次。";
        fl.fontSize = 13;
        fl.fontColor = [SKColor colorWithWhite:0.55 alpha:1];
        fl.position = CGPointMake(w / 2, h * 0.62);
        [self addChild:fl];
        [self makeButtonWithName:@"btn_retry" text:@"重整旗鼓" x:w / 2 y:h * 0.50 w:220
                           color:[SKColor colorWithRed:0.25 green:0.12 blue:0.12 alpha:1] fontSize:16];
    }
    [self makeButtonWithName:@"btn_shop" text:@"入鬼店" x:w / 2 y:h * 0.30 w:220
                       color:[SKColor colorWithRed:0.22 green:0.10 blue:0.25 alpha:1] fontSize:16];
    [self makeButtonWithName:@"btn_title" text:@"回标题" x:w / 2 y:h * 0.20 w:220
                       color:[SKColor colorWithRed:0.12 green:0.12 blue:0.16 alpha:1] fontSize:16];
}

// ---------------------------------------------------------------------------
// 鬼店
// ---------------------------------------------------------------------------
- (void)setupShop {
    self.mode = 2;
    [self clearAll];
    [self buildBackground];
    CGFloat w = self.size.width, h = self.size.height;

    SKLabelNode *title = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    title.text = @"鬼 店";
    title.fontSize = 32;
    title.fontColor = [SKColor colorWithRed:0.80 green:0.65 blue:0.85 alpha:1];
    title.position = CGPointMake(w / 2, h - 70);
    [self addChild:title];

    SKLabelNode *coins = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    coins.text = [NSString stringWithFormat:@"铜钱：%ld    材料：%ld", (long)self.coins, (long)self.materials];
    coins.fontSize = 14;
    coins.fontColor = [SKColor colorWithRed:0.90 green:0.80 blue:0.40 alpha:1];
    coins.position = CGPointMake(w / 2, h - 102);
    [self addChild:coins];

    CGFloat rowW = w - 50;
    for (NSInteger i = 0; i < 3; i++) {
        CGFloat y = h - 170 - i * 100;
        NSInteger level = [self upLevel:ShopKey(i)];
        NSInteger price = ShopBasePrice(i) * (level + 1);

        SKNode *row = [[SKNode alloc] init];
        row.name = [NSString stringWithFormat:@"btn_shop%ld", (long)i];
        row.position = CGPointMake(w / 2, y);
        row.zPosition = 30;
        SKShapeNode *bg = [SKShapeNode shapeNodeWithRect:CGRectMake(-rowW / 2, -38, rowW, 76) cornerRadius:10];
        bg.fillColor = [SKColor colorWithRed:0.10 green:0.08 blue:0.13 alpha:1];
        bg.strokeColor = [SKColor colorWithRed:0.45 green:0.35 blue:0.50 alpha:1];
        bg.lineWidth = 1;
        [row addChild:bg];

        SKLabelNode *nm = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
        nm.text = ShopName(i);
        nm.fontSize = 17;
        nm.fontColor = [SKColor colorWithWhite:0.88 alpha:1];
        nm.horizontalAlignmentMode = SKLabelHorizontalAlignmentModeLeft;
        nm.position = CGPointMake(-rowW / 2 + 14, 12);
        [row addChild:nm];

        SKLabelNode *ds = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
        ds.text = ShopDesc(i);
        ds.fontSize = 12;
        ds.fontColor = [SKColor colorWithWhite:0.55 alpha:1];
        ds.horizontalAlignmentMode = SKLabelHorizontalAlignmentModeLeft;
        ds.position = CGPointMake(-rowW / 2 + 14, -14);
        [row addChild:ds];

        SKLabelNode *lv = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
        lv.text = [NSString stringWithFormat:@"Lv.%ld/%ld", (long)level, (long)kUpgradeMax];
        lv.fontSize = 12;
        lv.fontColor = [SKColor colorWithWhite:0.65 alpha:1];
        lv.horizontalAlignmentMode = SKLabelHorizontalAlignmentModeRight;
        lv.position = CGPointMake(rowW / 2 - 14, 12);
        [row addChild:lv];

        SKLabelNode *pr = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
        pr.text = (level >= kUpgradeMax) ? @"已满" : [NSString stringWithFormat:@"¢ %ld", (long)price];
        pr.fontSize = 14;
        pr.fontColor = [SKColor colorWithRed:0.90 green:0.80 blue:0.40 alpha:1];
        pr.horizontalAlignmentMode = SKLabelHorizontalAlignmentModeRight;
        pr.position = CGPointMake(rowW / 2 - 14, -14);
        [row addChild:pr];

        [self addChild:row];
    }

    [self makeButtonWithName:@"btn_fight" text:@"去战斗" x:w / 2 - 70 y:110 w:130
                       color:[SKColor colorWithRed:0.15 green:0.25 blue:0.15 alpha:1] fontSize:16];
    [self makeButtonWithName:@"btn_title" text:@"回标题" x:w / 2 + 70 y:110 w:130
                       color:[SKColor colorWithRed:0.12 green:0.12 blue:0.16 alpha:1] fontSize:16];

    SKLabelNode *tip = [SKLabelNode labelNodeWithFontNamed:@"Helvetica"];
    tip.text = @"天材地宝，入肚成丹，永久强化。";
    tip.fontSize = 11;
    tip.fontColor = [SKColor colorWithWhite:0.40 alpha:1];
    tip.position = CGPointMake(w / 2, 160);
    [self addChild:tip];
}

- (void)buyItem:(NSInteger)i {
    NSInteger level = [self upLevel:ShopKey(i)];
    if (level >= kUpgradeMax) {
        [self showMsg:@"此项已至化境。"];
        return;
    }
    NSInteger price = ShopBasePrice(i) * (level + 1);
    if (self.coins < price) {
        [self showMsg:@"铜钱不足……"];
        return;
    }
    self.coins -= price;
    self.upgrades[ShopKey(i)] = @(level + 1);
    [self saveGame];
    [self setupShop];   // 重建界面刷新数值
}

// ---------------------------------------------------------------------------
// 游戏循环
// ---------------------------------------------------------------------------
- (void)update:(CFTimeInterval)dt {
    if (self.mode != 1) return;
    if (dt > 0.1) dt = 0.1;   // 防止切换后台后大步长

    // 能量被动积累
    self.energyAcc += kEnergyRegen * dt;
    if (self.energyAcc >= 1.0) {
        NSInteger g = (NSInteger)self.energyAcc;
        self.energy = MIN((CGFloat)[self maxEnergy], self.energy + g);
        self.energyAcc -= (CGFloat)g;
        [self refreshHUD];
    }

    // 波次控制
    if (self.wavePause > 0) {
        self.wavePause -= dt;
    } else if (self.toSpawn > 0) {
        self.spawnTimer -= dt;
        if (self.spawnTimer <= 0) {
            [self spawnEnemy];
            self.toSpawn--;
            self.spawnTimer = self.spawnInterval;
        }
    }

    // 敌人推进
    SKColor *slowCol = [SKColor colorWithRed:0.30 green:0.50 blue:0.75 alpha:1];
    for (EnemyNode *e in [self.enemies copy]) {
        if (e.slowTimer > 0) {
            e.slowTimer -= dt;
            e.body.fillColor = slowCol;
        } else {
            e.body.fillColor = e.baseColor;
        }
        CGFloat f = (e.slowTimer > 0) ? 0.45 : 1.0;
        CGPoint ep2 = e.position;
        ep2.x -= e.moveSpeed * f * dt;
        e.position = ep2;
        if (e.position.x <= kBaseLineX) {
            [self.enemies removeObject:e];
            [e removeFromParent];
            self.life -= 1;
            [self refreshHUD];
            [self showMsg:@"有东西越过了底线！"];
            if (self.life <= 0) {
                [self defeat];
                return;
            }
        }
    }

    // 波次清空 → 下一波 / 胜利
    if (self.toSpawn <= 0 && (NSInteger)self.enemies.count == 0 && self.wavePause <= 0) {
        if (self.wave < self.totalWaves) {
            self.wave++;
            self.toSpawn = self.perWave;
            self.wavePause = 1.6;
            self.spawnTimer = 0.4;
            [self refreshHUD];
            [self showMsg:[NSString stringWithFormat:@"第 %ld 波……", (long)self.wave]];
        } else {
            [self victory];
            return;
        }
    }

    // 能量条 & 天书按钮状态
    CGFloat es = MAX(0.001, self.energy / (CGFloat)[self maxEnergy]);
    self.energyFill.xScale = es;
    CGPoint ep = self.energyFill.position;
    ep.x = 190 + 75 * es;
    self.energyFill.position = ep;
    BOOL full = self.energy >= (CGFloat)[self maxEnergy];
    self.tianshuBg.fillColor = full
        ? [SKColor colorWithRed:0.55 green:0.45 blue:0.15 alpha:1]
        : [SKColor colorWithRed:0.15 green:0.13 blue:0.22 alpha:1];
}

// ---------------------------------------------------------------------------
// 触摸输入
// ---------------------------------------------------------------------------
- (void)touchesBegan:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event {
    UITouch *t = [touches anyObject];
    CGPoint p = [t locationInNode:self];
    NSArray<SKNode *> *hits = [self nodesAtPoint:p];

    EnemyNode *enemy = nil;
    CardNode *card = nil;
    NSString *btn = nil;
    for (SKNode *n in hits) {
        SKNode *cur = n;
        while (cur) {
            if (!enemy && [cur isKindOfClass:[EnemyNode class]]) enemy = (EnemyNode *)cur;
            if (!card && [cur isKindOfClass:[CardNode class]]) card = (CardNode *)cur;
            if (!btn && cur.name && [cur.name hasPrefix:@"btn_"]) btn = cur.name;
            cur = cur.parent;
        }
    }

    switch (self.mode) {
        case 0: {   // 标题
            if ([btn isEqualToString:@"btn_new"]) {
                [self newGame];
            } else if ([btn isEqualToString:@"btn_continue"]) {
                [self startBattleWithStage:self.unlocked];
            } else if ([btn isEqualToString:@"btn_rename"]) {
                if (self.onRenameRequest) self.onRenameRequest();
            }
            break;
        }
        case 1: {   // 战斗（选中符咒时优先对敌人出牌）
            if (enemy && self.selectedCard) {
                [self playOnEnemy:enemy withCard:self.selectedCard];
            } else if ([btn isEqualToString:@"btn_tianshu"]) {
                [self castTianshu];
            } else if (card) {
                NSDictionary *info = CardInfo(card.type);
                if ([info[@"instant"] boolValue]) {
                    [self playInstant:card];
                } else {
                    [self selectCard:card];
                }
            } else {
                [self deselectCard];
            }
            break;
        }
        case 2: {   // 鬼店
            if ([btn hasPrefix:@"btn_shop"]) {
                NSInteger idx = [[btn substringFromIndex:8] integerValue];   // "btn_shop" 长8
                [self buyItem:idx];
            } else if ([btn isEqualToString:@"btn_fight"]) {
                [self startBattleWithStage:self.unlocked];
            } else if ([btn isEqualToString:@"btn_title"]) {
                [self setupTitle];
            }
            break;
        }
        case 3: {   // 结算
            if ([btn isEqualToString:@"btn_next"]) {
                [self startBattleWithStage:self.lastCleared + 1];
            } else if ([btn isEqualToString:@"btn_retry"]) {
                [self startBattleWithStage:self.stageIdx];
            } else if ([btn isEqualToString:@"btn_shop"]) {
                [self setupShop];
            } else if ([btn isEqualToString:@"btn_title"]) {
                [self setupTitle];
            }
            break;
        }
        default:
            break;
    }
}

@end

// ============================================================================
// ViewController：创建 SKView 并呈现场景
// ============================================================================
@interface GameViewController : UIViewController <UITextFieldDelegate>
@property (nonatomic, strong) GameScene *scene;
@property (nonatomic, strong) UITextField *nameField;
@end

@implementation GameViewController

- (void)loadView {
    SKView *sv = [[SKView alloc] initWithFrame:[UIScreen mainScreen].bounds];
    sv.backgroundColor = [SKColor blackColor];
    self.view = sv;
    GameScene *scene = [[GameScene alloc] initWithSize:sv.bounds.size];
    scene.scaleMode = SKSceneScaleModeAspectFill;
    self.scene = scene;
    __weak typeof(self) ws = self;
    scene.onRenameRequest = ^{ [ws showNameField]; };
    [sv presentScene:scene];
    [self setupNameField];
}

- (void)setupNameField {
    CGSize b = [UIScreen mainScreen].bounds.size;
    UITextField *tf = [[UITextField alloc] initWithFrame:CGRectMake(b.width/2 - 150, b.height/2 - 28, 300, 56)];
    tf.hidden = YES;
    tf.borderStyle = UITextBorderStyleRoundedRect;
    tf.placeholder = @"输入角色名";
    tf.font = [UIFont systemFontOfSize:20];
    tf.textColor = [UIColor whiteColor];
    tf.backgroundColor = [UIColor colorWithWhite:0.12 alpha:0.96];
    tf.keyboardAppearance = UIKeyboardAppearanceDark;
    tf.returnKeyType = UIReturnKeyDone;
    tf.autocorrectionType = UITextAutocorrectionTypeNo;
    tf.delegate = self;
    [self.view addSubview:tf];
    self.nameField = tf;
}

- (void)showNameField {
    self.nameField.text = self.scene.roleName;
    self.nameField.hidden = NO;
    [self.nameField becomeFirstResponder];
}

- (BOOL)textFieldShouldReturn:(UITextField *)tf {
    [self.scene applyRoleName:tf.text];
    tf.hidden = YES;
    [tf resignFirstResponder];
    return YES;
}

- (BOOL)prefersStatusBarHidden {
    return YES;
}

- (BOOL)shouldAutorotate {
    return YES;
}

@end

// ============================================================================
// AppDelegate + main
// ============================================================================
@interface AppDelegate : UIResponder <UIApplicationDelegate>
@property (nonatomic, strong) UIWindow *window;
@end

@implementation AppDelegate

- (BOOL)application:(UIApplication *)application
didFinishLaunchingWithOptions:(NSDictionary *)launchOptions {
    self.window = [[UIWindow alloc] initWithFrame:[UIScreen mainScreen].bounds];
    self.window.rootViewController = [[GameViewController alloc] init];
    [self.window makeKeyAndVisible];
    return YES;
}

@end

int main(int argc, char *argv[]) {
    @autoreleasepool {
        return UIApplicationMain(argc, argv, nil, NSStringFromClass([AppDelegate class]));
    }
}