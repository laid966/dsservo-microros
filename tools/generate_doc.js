const fs = require('fs');
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  Header, Footer, AlignmentType, HeadingLevel, BorderStyle, WidthType,
  ShadingType, PageNumber, PageBreak, LevelFormat, ExternalHyperlink,
  TableOfContents, TabStopType, TabStopPosition
} = require('docx');

// ============================================================
// 工具函数
// ============================================================
const border = { style: BorderStyle.SINGLE, size: 1, color: "AAAAAA" };
const borders = { top: border, bottom: border, left: border, right: border };
const cellMargins = { top: 60, bottom: 60, left: 100, right: 100 };

function heading1(text) {
  return new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(text)] });
}
function heading2(text) {
  return new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(text)] });
}
function heading3(text) {
  return new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(text)] });
}
function para(text, opts = {}) {
  return new Paragraph({
    spacing: { after: 120, line: 360 },
    ...opts,
    children: [new TextRun({ text, font: "Arial", size: 22, ...opts.run })]
  });
}
function boldPara(text) {
  return para(text, { run: { bold: true } });
}
function codeBlock(code) {
  const lines = code.split('\n');
  return lines.map((line, i) => new Paragraph({
    spacing: { after: 0, line: 280 },
    shading: { fill: "F5F5F5", type: ShadingType.CLEAR },
    indent: { left: 360 },
    children: [new TextRun({ text: line || " ", font: "Courier New", size: 18 })]
  }));
}
function inlineCode(text) {
  return new TextRun({ text, font: "Courier New", size: 20, shading: { fill: "F0F0F0", type: ShadingType.CLEAR } });
}
function emptyLine() {
  return new Paragraph({ spacing: { after: 60 }, children: [] });
}

function cell(text, opts = {}) {
  return new TableCell({
    borders,
    width: opts.width ? { size: opts.width, type: WidthType.DXA } : undefined,
    shading: opts.shading ? { fill: opts.shading, type: ShadingType.CLEAR } : undefined,
    margins: cellMargins,
    children: [new Paragraph({
      spacing: { after: 0 },
      children: [new TextRun({ text, font: "Arial", size: 20, bold: opts.bold || false })]
    })]
  });
}

// ============================================================
// 文档内容
// ============================================================
const children = [];

// ===== 封面 =====
children.push(new Paragraph({ spacing: { before: 3000 }, children: [] }));
children.push(new Paragraph({
  alignment: AlignmentType.CENTER,
  spacing: { after: 200 },
  children: [new TextRun({ text: "ESP32-P4 舵机控制系统", font: "Arial", size: 52, bold: true, color: "1A5276" })]
}));
children.push(new Paragraph({
  alignment: AlignmentType.CENTER,
  spacing: { after: 100 },
  children: [new TextRun({ text: "FreeRTOS · DSServo · micro-ROS", font: "Arial", size: 32, color: "5DADE2" })]
}));
children.push(new Paragraph({
  alignment: AlignmentType.CENTER,
  spacing: { after: 600 },
  children: [new TextRun({ text: "系统学习与开发指南", font: "Arial", size: 28, color: "888888" })]
}));
children.push(new Paragraph({
  alignment: AlignmentType.CENTER,
  children: [new TextRun({ text: "2026-05-08", font: "Arial", size: 24, color: "AAAAAA" })]
}));

// ===== 目录页 =====
children.push(new Paragraph({ children: [new PageBreak()] }));
children.push(heading1("目录"));
children.push(new TableOfContents("Table of Contents", { hyperlink: true, headingStyleRange: "1-3" }));

// ============================================================
// 第一章：项目总览
// ============================================================
children.push(new Paragraph({ children: [new PageBreak()] }));
children.push(heading1("第一章 项目总览"));

children.push(heading2("1.1 项目文件结构"));
children.push(para("以下是你当前项目的完整文件结构，请对照 IDE 中的目录阅读："));

children.push(...codeBlock(
`dsservo2/
├── CMakeLists.txt                 # ESP-IDF 项目顶层 CMake 配置
├── sdkconfig                      # ESP-IDF SDK 配置文件
├── main/
│   ├── CMakeLists.txt             # main 组件的 CMake 配置
│   └── main.cpp                   # ★ 主程序 (你修改的核心文件)
├── components/
│   └── ds_servo/
│       ├── CMakeLists.txt         # ds_servo 组件配置
│       ├── include/
│       │   └── DSServo.h          # 舵机驱动库头文件 (协议定义)
│       └── DSServo.cpp            # 舵机驱动库实现 (协议收发)
└── build/                         # 编译产物 (自动生成, 不用管)`));

children.push(heading2("1.2 项目架构总览"));
children.push(para("整个系统的运行逻辑如下图所示。你可以把它理解为\"两个大脑 + 一根共享神经\"："));

children.push(emptyLine());
children.push(boldPara("两个 FreeRTOS 任务 (大脑)"));
children.push(para("感知任务 (perception_task)：优先级 6，每 100ms 唤醒一次，轮询所有舵机的位置和状态。一旦发现有舵机报告异常（过热/过流/堵转等），立即抢占串口总线，广播关闭所有舵机扭矩，保护硬件安全。"));
children.push(para("控制任务 (control_task)：优先级 5，每 33ms 唤醒一次。遍历所有舵机，检查各自的\"闹钟\"是否到点——到点了就下发新的位置指令，没到点就跳过。这使得 4 个舵机可以各自按不同节奏独立运动。"));

children.push(emptyLine());
children.push(boldPara("一个互斥锁 (Mutex)"));
children.push(para("因为 485 总线是半双工的——同一时刻只能有一个人在说话。互斥锁 uart_mutex 确保感知任务和控制任务不会同时操作串口导致数据冲突。"));

children.push(emptyLine());
children.push(boldPara("一个舵机驱动库 (DSServo)"));
children.push(para("封装了舵机协议的底层细节：数据包拼装、校验和计算、串口收发。main.cpp 不直接拼协议包，只调用 setPosition()、getPosition() 等高层 API。"));

// ============================================================
// 第二章：舵机协议
// ============================================================
children.push(new Paragraph({ children: [new PageBreak()] }));
children.push(heading1("第二章 舵机通信协议解析"));

children.push(heading2("2.1 物理层"));
children.push(para("你的舵机使用 UART-TTL 半双工通信："));
children.push(...codeBlock(
`波特率: 1000000 (1M bps)
数据位: 8 bit
停止位: 1 bit
校验位: 无
通信方式: 半双工 (主机问 → 舵机答)
舵机 ID: 1~250 (254 = 广播ID)`));

children.push(heading2("2.2 指令包格式 (主机 → 舵机)"));
children.push(para("每条指令由 6+N 字节组成。以\"让 ID=1 的舵机转到位置 2000，耗时 500ms\"为例："));
children.push(...codeBlock(
`字节:  FF  FF  01  07  03  2A  07  D0  03  E8  DA
含义:  帧头     ID  长度 写   ─── 参数区 ───  校验和
                          地址 位置  时间
                         0x2A 2000  1000ms`));

children.push(emptyLine());
children.push(boldPara("帧头：固定 0xFF 0xFF，表示一帧开始"));
children.push(boldPara("ID：目标舵机编号，254(0xFE) 为广播"));
children.push(boldPara("长度 = 参数个数 + 2（等于 ID字节 + 指令字节 + 参数N字节）"));
children.push(boldPara("指令类型：见下表"));
children.push(boldPara("参数：变长，写指令时首字节是寄存器地址"));
children.push(boldPara("校验和 = (~ (ID + 长度 + 指令 + 所有参数字节)) & 0xFF"));

children.push(heading2("2.3 应答包格式 (舵机 → 主机)"));
children.push(para("舵机回复的帧头不一样，用 0xFF 0xF5 表示\"这是应答\"。中间多了一个\"错误状态\"字节："));
children.push(...codeBlock(
`字节:  FF  F5  01  03  00  20   DB
含义:  帧头     ID  长度 状态 参数 校验和
                        0=正常
                        非0=异常`));

children.push(heading2("2.4 指令类型速查表"));

const cmdTable = new Table({
  width: { size: 9360, type: WidthType.DXA },
  columnWidths: [1500, 1300, 2200, 4360],
  rows: [
    new TableRow({ children: [
      cell("指令名", { bold: true, shading: "D5E8F0" }),
      cell("指令值", { bold: true, shading: "D5E8F0" }),
      cell("参数长度", { bold: true, shading: "D5E8F0" }),
      cell("用途说明", { bold: true, shading: "D5E8F0" }),
    ]}),
    new TableRow({ children: [ cell("PING"), cell("0x01"), cell("0"), cell("查询舵机是否在线") ]}),
    new TableRow({ children: [ cell("READ DATA"), cell("0x02"), cell("2"), cell("读取指定寄存器数据") ]}),
    new TableRow({ children: [ cell("WRITE DATA"), cell("0x03"), cell(">=2"), cell("立即写数据到寄存器") ]}),
    new TableRow({ children: [ cell("REG WRITE"), cell("0x04"), cell(">=2"), cell("异步写(缓存,等ACTION执行)") ]}),
    new TableRow({ children: [ cell("ACTION"), cell("0x05"), cell("0"), cell("广播执行所有缓存的REG WRITE") ]}),
    new TableRow({ children: [ cell("RESET"), cell("0x06"), cell("0"), cell("恢复出厂设置") ]}),
    new TableRow({ children: [ cell("SYNC WRITE"), cell("0x83"), cell(">=2"), cell("同步写(一次控制多个舵机)") ]}),
  ]
});
children.push(cmdTable);

children.push(heading2("2.5 关键寄存器"));
children.push(para("你代码中常用的寄存器（完整寄存器表见协议文档第9-12页）："));

const regTable = new Table({
  width: { size: 9360, type: WidthType.DXA },
  columnWidths: [1300, 2000, 1100, 4960],
  rows: [
    new TableRow({ children: [
      cell("地址", { bold: true, shading: "D5E8F0" }),
      cell("名称", { bold: true, shading: "D5E8F0" }),
      cell("类型", { bold: true, shading: "D5E8F0" }),
      cell("说明", { bold: true, shading: "D5E8F0" }),
    ]}),
    new TableRow({ children: [ cell("0x05"), cell("舵机ID"), cell("R/W"), cell("1~250, 254=广播") ]}),
    new TableRow({ children: [ cell("0x1D"), cell("扭矩开关"), cell("R/W"), cell("0=关, 1=开") ]}),
    new TableRow({ children: [ cell("0x1E"), cell("波特率"), cell("R/W"), cell("1~9 对应 9600~1M, 改后需断电重启") ]}),
    new TableRow({ children: [ cell("0x2A-0x2B"), cell("目标位置"), cell("R/W"), cell("0~4095, 大端16bit") ]}),
    new TableRow({ children: [ cell("0x2C-0x2D"), cell("运行时间"), cell("R/W"), cell("ms, 0=全速") ]}),
    new TableRow({ children: [ cell("0x30"), cell("锁标志"), cell("W"), cell("改EEPROM前需写0x00解锁, 改完写0x01上锁") ]}),
    new TableRow({ children: [ cell("0x38-0x39"), cell("当前位置"), cell("R"), cell("0~4095") ]}),
    new TableRow({ children: [ cell("0x3A-0x3B"), cell("当前速度"), cell("R"), cell("单位: 度/秒") ]}),
    new TableRow({ children: [ cell("0x3E"), cell("当前电压"), cell("R"), cell("单位: V") ]}),
    new TableRow({ children: [ cell("0x3F"), cell("当前温度"), cell("R"), cell("单位: 摄氏度") ]}),
  ]
});
children.push(regTable);

children.push(heading2("2.6 波特率修改流程 (含锁机制)"));
children.push(para("修改波特率（寄存器 0x1E）需要先解锁 EEPROM 写保护，这是你问到的\"锁\"机制："));
children.push(...codeBlock(
`// 在 DSServo.cpp 中实现:
esp_err_t DSServo::setServoBaudRate(uint8_t id, uint8_t baud_val) {
    // ① 解锁: 向 0x30 写入 0x00
    sendPacket(id, DS_CMD_WRITE, {0x30, 0x00}, 2);
    vTaskDelay(20ms);

    // ② 写波特率: 向 0x1E 写入目标值
    sendPacket(id, DS_CMD_WRITE, {0x1E, baud_val}, 2);
    vTaskDelay(20ms);

    // ③ 上锁: 向 0x30 写入 0x01
    sendPacket(id, DS_CMD_WRITE, {0x30, 0x01}, 2);

    // ④ 断电重启舵机后新波特率才生效!
}`));
children.push(para("这就是 smart_baud_init() 中调用的函数。你的项目现在已经能自动处理混合波特率场景了。"));

children.push(heading2("2.7 状态码 (异常检测)"));
children.push(para("舵机应答包的第5字节是状态码。每个 bit 代表一种故障，你的感知任务就是检查这个字节："));
children.push(...codeBlock(
`bit7 bit6 bit5 bit4 bit3 bit2 bit1 bit0
 保留  保留  保留  堵转  过流  过温  过压  欠压

判断方式:
  status & 0x10  →  堵转 (齿轮卡死或负载过大)
  status & 0x08  →  过流 (电流超标)
  status & 0x04  →  过温 (电机过热)
  status & 0x02  →  过压
  status & 0x01  →  欠压`));

// ============================================================
// 第三章：FreeRTOS
// ============================================================
children.push(new Paragraph({ children: [new PageBreak()] }));
children.push(heading1("第三章 FreeRTOS 深度解析"));

children.push(heading2("3.1 为什么需要 RTOS？"));
children.push(para("如果不使用 RTOS（裸机编程），你的代码会是这样："));
children.push(...codeBlock(
`void main() {
    while(1) {
        // 必须手动安排一切...
        read_all_servos();     // 读了 100ms
        control_all_servos();  // 控制了 50ms
        // 如果上面某一步卡住了，整个系统就停了
    }
}`));
children.push(para("问题：读取舵机时如果某个舵机超时（不回复），所有控制都会延迟。舵机在运动中的紧急异常也无法及时响应。"));
children.push(emptyLine());
children.push(para("使用 RTOS 后，\"感知\"和\"控制\"变成两个独立的任务，RTOS 内核自动在它们之间切换。感知任务里某个舵机超时了，不影响控制任务继续下发指令——内核会暂停超时的任务，把 CPU 交给另一个任务。"));

children.push(heading2("3.2 任务 (Task) — 独立执行线程"));
children.push(para("一个 FreeRTOS 任务就是一个\"永不返回的函数\"。看你的代码中的控制任务骨架："));
children.push(...codeBlock(
`// 任务函数 = 一个包含无限循环的函数
static void control_task(void *arg) {
    // 初始化...
    TickType_t last_wake = xTaskGetTickCount();  // 记录"上次醒来"的时间

    while (1) {
        // === 业务逻辑 ===
        xSemaphoreTake(uart_mutex, portMAX_DELAY);  // 拿锁
        for (int i = 0; i < SERVO_COUNT; i++) {
            // ... 下发位置指令 ...
        }
        xSemaphoreGive(uart_mutex);                 // 放锁

        // 精确延时: 从"上次醒来时间"往后推 33ms
        vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(33));
    }
}

// 在 app_main 中创建任务
xTaskCreate(control_task,   // 函数名
            "control",      // 任务名 (调试用)
            4096,           // 栈大小 (字节)
            NULL,           // 传给任务的参数
            5,              // 优先级 (数字越大越高)
            NULL);          // 任务句柄 (不用就填NULL)`));

children.push(emptyLine());
children.push(boldPara("vTaskDelayUntil vs vTaskDelay"));
children.push(para("vTaskDelay(100ms)：从现在起死等 100ms。如果任务这次执行花了 5ms，实际周期是 105ms——会漂移。"));
children.push(para("vTaskDelayUntil(&last, 100ms)：从\"上次计划的醒来时间\"往后推 100ms。即使任务执行花了 5ms，周期始终是准确的 100ms。你的控制任务和感知任务都用了这个——保证频率精准。"));

children.push(heading2("3.3 优先级与抢占"));
children.push(para("你的代码中："));
children.push(...codeBlock(
`感知任务 优先级 = 6    (高)
控制任务 优先级 = 5    (低)`));
children.push(para("FreeRTOS 的调度规则很简单："));
children.push(para("1. 始终运行\"就绪态中优先级最高\"的任务"));
children.push(para("2. 同等优先级下，时间片轮转（每个任务轮流跑一个 tick = 1ms）"));
children.push(para("3. 如果高优先级任务就绪了（比如感知任务到了 100ms 该醒了），会立即抢占低优先级任务"));
children.push(emptyLine());
children.push(para("为什么感知任务优先级更高？假设控制任务正在下发指令，突然感知任务到点了该读舵机状态——高优先级的感知任务可以立即抢占总线，查到异常就能马上急停。如果反过来（控制优先级高），感知任务只能排队等控制任务释放 CPU，异常响应就会延迟。"));

children.push(heading2("3.4 互斥锁 (Mutex) — 共享资源保护"));
children.push(para("你的串口总线是\"共享资源\"——两个任务都要用它。如果没有互斥锁："));
children.push(...codeBlock(
`时间线:
  T1: 感知任务开始发送 "读位置" 指令 FF FF 01 04 ...
  T2: 控制任务插入, 也开始发送!  → 总线上的数据变成乱码
  T3: 舵机收到乱码, 无法解析, 无应答
  T4: 两个任务都超时, 系统异常`));
children.push(emptyLine());
children.push(para("有了互斥锁："));
children.push(...codeBlock(
`xSemaphoreTake(uart_mutex, portMAX_DELAY);  // "我进临界区了, 别人别进来"
// ... 操作串口 ...                           // 这段时间是"安全的"
xSemaphoreGive(uart_mutex);                 // "我用完了, 你们可以进来了"`));
children.push(para("注意：临界区内的代码越短越好。如果在锁里做了耗时操作（比如一个舵机超时等了 100ms），另一个任务就会被阻塞 100ms。这就是为什么在 receivePacket 中去掉了多余的 vTaskDelay——减少持锁时间。"));

children.push(heading2("3.5 FreeRTOS 在你的代码中的完整调用链"));
children.push(para("以下是 FreeRTOS API 在你的 main.cpp 中的每一次出现及其作用："));

const rtosTable = new Table({
  width: { size: 9360, type: WidthType.DXA },
  columnWidths: [2800, 1600, 4960],
  rows: [
    new TableRow({ children: [
      cell("API 调用", { bold: true, shading: "D5E8F0" }),
      cell("位置", { bold: true, shading: "D5E8F0" }),
      cell("作用", { bold: true, shading: "D5E8F0" }),
    ]}),
    new TableRow({ children: [
      cell("xSemaphoreCreateMutex()"),
      cell("app_main"),
      cell("创建互斥锁，保护串口总线")
    ]}),
    new TableRow({ children: [
      cell("xTaskCreate(perception...)"),
      cell("app_main"),
      cell("创建感知任务，优先级6")
    ]}),
    new TableRow({ children: [
      cell("xTaskCreate(control...)"),
      cell("app_main"),
      cell("创建控制任务，优先级5")
    ]}),
    new TableRow({ children: [
      cell("xSemaphoreTake()"),
      cell("两个任务"),
      cell("获取互斥锁，进入临界区")
    ]}),
    new TableRow({ children: [
      cell("xSemaphoreGive()"),
      cell("两个任务"),
      cell("释放互斥锁，离开临界区")
    ]}),
    new TableRow({ children: [
      cell("vTaskDelayUntil()"),
      cell("两个任务"),
      cell("精确周期延时（30Hz/10Hz）")
    ]}),
    new TableRow({ children: [
      cell("vTaskDelay()"),
      cell("smart_baud_init"),
      cell("简单延时（初始化阶段用）")
    ]}),
    new TableRow({ children: [
      cell("vTaskDelete(NULL)"),
      cell("control_task"),
      cell("紧急停止时任务自我销毁")
    ]}),
  ]
});
children.push(rtosTable);

children.push(heading2("3.6 任务栈大小与看门狗"));
children.push(para("你两个任务的栈大小都是 4096 字节。如果以后加了局部变量、函数嵌套层级加深，栈可能不够用（导致栈溢出，系统崩溃）。建议："));
children.push(para("增加栈大小到 8192 如果你在任务里使用了大数组或者 printf（printf 很耗栈）。"));
children.push(para("开启栈溢出检测：在 sdkconfig 中搜索 CONFIG_FREERTOS_CHECK_STACK_OVERFLOW，设为 2。这样栈溢出时系统会报警而不是默默崩溃。"));

// ============================================================
// 第四章：代码解读
// ============================================================
children.push(new Paragraph({ children: [new PageBreak()] }));
children.push(heading1("第四章 main.cpp 逐段解读"));

children.push(heading2("4.1 配置区 (第7-36行)"));
children.push(para("这是你日常修改最多的区域。所有可调参数集中在这里："));
children.push(...codeBlock(
`#define SERVO_BAUD_RATE     1000000  // <-- 改波特率只需改这一个数字
#define SERVO_FACTORY_BAUD  115200   //     出厂默认波特率

#define CONTROL_FREQ_HZ    30        // <-- 改控制频率改这里
#define PERCEPTION_FREQ_HZ 10        // <-- 改感知频率改这里

constexpr uint8_t SERVO_IDS[] = {1, 2, 3, 4};  // <-- 增减舵机改这个数组`));
children.push(para("说明：SERVO_COUNT 通过 sizeof 自动计算，你改了 SERVO_IDS 数组长度，它会自动跟着变。不需要手动维护两个数字。"));

children.push(heading2("4.2 运动序列 (第38-80行)"));
children.push(para("每个舵机拥有独立的运动序列——一组 {位置, 时间} 数据对。以舵机1为例："));
children.push(...codeBlock(
`constexpr MotionStep MOTION_SERVO_1[] = {
    {2000, 500},   // 第1步: 转到位置2000, 耗时500ms
    {1000, 500},   // 第2步: 转到位置1000, 耗时500ms
    {3000, 800},   // 第3步: 转到位置3000, 耗时800ms
    {1000, 300},   // 第4步: 快回到1000,  耗时300ms  → 然后循环回第1步
};`));
children.push(para("get_motion_table(id) 函数根据舵机 ID 返回对应的运动表。ID 5 以上的舵机没有专门的运动表，使用默认的两步交替序列。要给更多舵机定义不同的运动模式，照着 MOTION_SERVO_1 的格式新增数组，并在 switch 里加一个 case 即可。"));

children.push(heading2("4.3 智能波特率初始化 (第92-218行)"));
children.push(para("smart_baud_init() 是你代码中最复杂的初始化逻辑。它的决策流程："));
children.push(...codeBlock(
`启动
 │
 ├─ ① 用目标波特率(1M)扫描所有舵机
 │    ├─ 全在线 → 直接运行 (最常见的路径, 0秒延迟)
 │    └─ 有缺失 ↓
 │
 ├─ ② 降到出厂波特率(115200)扫描
 │    └─ 找到出厂状态的舵机 ↓
 │
 ├─ ③ 逐个升级: 解锁(0x30=0x00) → 写波特率(0x1E=9) → 上锁(0x30=0x01)
 │
 ├─ ④ 倒计时8秒, 提示你断电重启舵机 (波特率修改须重新上电生效)
 │
 └─ ⑤ 切回1M, ping验证, 打印最终在线列表`));

children.push(heading2("4.4 控制任务 (第224-271行) — 30Hz"));
children.push(para("这是控制任务的核心逻辑，逐行解释："));

children.push(...codeBlock(
`while (1) {
    xSemaphoreTake(uart_mutex, portMAX_DELAY);  // ① 拿锁, 独占总线

    for (int i = 0; i < SERVO_COUNT; i++) {     // ② 遍历所有舵机
        ServoState& st = servo_states[i];

        if (tick < st.next_tick) continue;       // ③ "闹钟没响" → 跳过这个舵机

        // ④ "闹钟响了" → 取运动表的下一步
        MotionTable mt = get_motion_table(id);
        const MotionStep& step = mt.steps[st.step_index];

        servo.setPosition(id, step.position, step.time_ms);  // ⑤ 下发指令

        // ⑥ 设置下一次闹钟 = 当前tick + 运动时长(转成tick单位)
        st.next_tick = tick + (step.time_ms * 30) / 1000;
        st.step_index = (st.step_index + 1) % mt.count;      // ⑦ 推进到下一步
    }

    xSemaphoreGive(uart_mutex);                  // ⑧ 放锁

    tick++;                                      // ⑨ tick计数+1
    vTaskDelayUntil(&last_wake, period);         // ⑩ 精确等待到下一个33ms周期
}`));

children.push(para("关键理解：不是每 33ms 所有舵机都收到指令。每个舵机有独立的 next_tick，只有当前 tick >= 它的 next_tick 时才发指令。所以 4 个舵机真正做到了\"不同时刻做不同动作\"。"));

children.push(heading2("4.5 感知任务 (第277-330行) — 10Hz"));
children.push(para("感知任务的关键机制："));
children.push(para("读位置的同时，舵机的状态码已经被缓存到 _last_status[] 里了。getServoStatus(id) 只是把这个缓存读出来——不需要额外发一次通信。"));

children.push(...codeBlock(
`int16_t pos = servo.getPosition(id);    // 发读指令 → 收回复 (回复里含状态码)
uint8_t status = servo.getServoStatus(id); // 读缓存的状态码, 不通信!

if (status != 0) {                       // 异常!
    emergency_stop = true;               // 全局急停标志
    servo.setTorque(DS_BROADCAST_ID, false); // 广播关掉所有舵机扭矩
    // 打印具体异常类型...
}`));

children.push(heading2("4.6 紧急停止机制"));
children.push(para("这是一个\"用空间换安全\"的设计："));
children.push(para("1. 感知任务发现异常 → 设置 emergency_stop = true + 广播关扭矩"));
children.push(para("2. 控制任务下一轮醒来 → 看到 emergency_stop == true → vTaskDelete(NULL) 自我销毁"));
children.push(para("3. 感知任务持续运行（用了 continue 而不是 vTaskDelete），仍可监控舵机状态"));
children.push(para("这样即使控制任务已经销毁，感知任务还能告诉你舵机的状态变化（比如过热温度降下来了没有）。"));

// ============================================================
// 第五章：micro-ROS
// ============================================================
children.push(new Paragraph({ children: [new PageBreak()] }));
children.push(heading1("第五章 在 ESP32 上部署 micro-ROS"));

children.push(heading2("5.1 什么是 micro-ROS？"));
children.push(para("micro-ROS 是 ROS 2（机器人操作系统）在微控制器上的移植版。它让你用极少的资源（几十 KB 内存）在 ESP32 这样的 MCU 上运行 ROS 2 节点，通过 DDS-XRCE 协议与上位机（PC 端的 ROS 2）通信。"));
children.push(emptyLine());
children.push(para("核心价值：你的 ESP32 控制舵机、读取传感器，上位机(PC/树莓派)跑 SLAM、路径规划、AI 推理。两端通过 micro-ROS 统一话题(Topic)通信——上位机发布位置指令，ESP32 执行并回传舵机状态。"));

children.push(heading2("5.2 架构图"));
children.push(para("micro-ROS 与你的代码结合后的架构："));
children.push(...codeBlock(
`┌─────────────────────────────────────────────────┐
│  PC / 树莓派 (上位机)                            │
│  ROS 2 + 路径规划 / SLAM / AI                   │
│  micro-ROS Agent (串口/UDP)                     │
└─────────────────┬───────────────────────────────┘
                  │ UART / WiFi
┌─────────────────┴───────────────────────────────┐
│  ESP32-P4 (下位机)                               │
│                                                 │
│  ┌──────────────────────────────────────────┐  │
│  │  micro-ROS Client (rclc)                 │  │
│  │  ├─ Subscriber: /servo/command           │  │
│  │  └─ Publisher:  /servo/feedback          │  │
│  └──────────────┬───────────────────────────┘  │
│                 │                                │
│  ┌──────────────┴───────────────────────────┐  │
│  │  FreeRTOS 任务 (你的代码)                 │  │
│  │  ├─ control_task    (30Hz)               │  │
│  │  └─ perception_task (10Hz)               │  │
│  └──────────────┬───────────────────────────┘  │
│                 │                                │
│  ┌──────────────┴───────────────────────────┐  │
│  │  DSServo 驱动库                           │  │
│  │  └─ UART → 舵机总线                       │  │
│  └──────────────────────────────────────────┘  │
└─────────────────────────────────────────────────┘`));

children.push(heading2("5.3 环境搭建步骤"));
children.push(para("以下是在 ESP-IDF 项目中集成 micro-ROS 的完整步骤："));

children.push(heading3("Step 1: 安装 micro-ROS 组件"));
children.push(para("在项目根目录下克隆 micro_ros_espidf_component："));
children.push(...codeBlock(
`cd dsservo2
mkdir -p components
cd components
git clone https://github.com/micro-ROS/micro_ros_espidf_component.git`));

children.push(heading3("Step 2: 配置 CMakeLists.txt"));
children.push(para("在项目顶层 CMakeLists.txt (dsservo2/CMakeLists.txt) 中添加 micro-ROS 依赖："));
children.push(...codeBlock(
`cmake_minimum_required(VERSION 3.16)
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(dsservo2)

# micro-ROS 需要在 project() 之后引入
list(APPEND EXTRA_COMPONENT_DIRS components/micro_ros_espidf_component)`));

children.push(heading3("Step 3: 配置 sdkconfig"));
children.push(para("运行 menuconfig 配置："));
children.push(...codeBlock(
`idf.py menuconfig

# 关键配置项:
# → micro-ROS Settings
#   → micro-ROS client library → rclc (推荐)
#   → micro-ROS transport → UART (先用串口, 稳定后换WiFi/UDP)
#   → UART port number → 2 (用和舵机不同的串口!)
#   → FreeRTOS → Tick rate → 1000 Hz
#   → FreeRTOS → Task stack size → 4096+
#   → Compiler options → C++ exceptions → Enable`));

children.push(heading3("Step 4: 创建工作区目录"));
children.push(para("在项目中新建一个文件夹放 micro-ROS 相关代码："));
children.push(...codeBlock(
`mkdir -p main/uros`));

children.push(heading2("5.4 micro-ROS 代码示例"));
children.push(para("创建一个新的头文件 main/uros/uros_bridge.h 来封装 micro-ROS 功能："));

children.push(...codeBlock(
`// main/uros/uros_bridge.h
#pragma once
#include "DSServo.h"

// micro-ROS 初始化 (在 app_main 早期调用一次)
void uros_init();

// 发布舵机反馈 (在感知任务中每100ms调用一次)
void uros_publish_feedback(uint8_t id, int16_t pos, uint8_t status);

// 检查是否有新的位置指令 (在控制任务中每33ms调用一次)
bool uros_get_command(uint8_t id, uint16_t* out_pos, uint16_t* out_time);

// 订阅回调类型: 收到 /servo/command 时触发
// 消息格式: {id, position, time_ms}`));

children.push(emptyLine());
children.push(para("对应实现文件 main/uros/uros_bridge.cpp 的核心框架："));

children.push(...codeBlock(
`// main/uros/uros_bridge.cpp
#include "uros_bridge.h"
#include <rcl/rcl.h>
#include <rclc/rclc.h>
#include <std_msgs/msg/int32_multi_array.h>

static rclc_support_t support;
static rcl_allocator_t allocator;
static rcl_node_t node;

// 订阅者: 接收来自上位机的位置指令
static rcl_subscription_t sub_command;
static std_msgs__msg__Int32MultiArray cmd_msg;

// 发布者: 回传舵机状态
static rcl_publisher_t pub_feedback;
static std_msgs__msg__Int32MultiArray fb_msg;

// micro-ROS executor (在独立FreeRTOS任务中spin)
static rclc_executor_t executor;

void uros_init() {
    allocator = rcl_get_default_allocator();

    // 初始化 micro-ROS transport (UART)
    rclc_support_init(&support, 0, NULL, &allocator);

    // 创建节点
    rclc_node_init_default(&node, "servo_controller", "", &support);

    // 创建订阅者: /servo/command 话题
    rclc_subscription_init_default(
        &sub_command, &node,
        ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Int32MultiArray),
        "/servo/command");

    // 创建发布者: /servo/feedback 话题
    rclc_publisher_init_default(
        &pub_feedback, &node,
        ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Int32MultiArray),
        "/servo/feedback");

    // 创建 executor
    rclc_executor_init(&executor, &support.context, 1, &allocator);
    rclc_executor_add_subscription(&executor, &sub_command, &cmd_msg,
                                    &uros_command_callback, ON_NEW_DATA);
}

// micro-ROS spin 任务 (占用一个FreeRTOS任务)
static void uros_spin_task(void *arg) {
    while (1) {
        rclc_executor_spin_some(&executor, RCL_MS_TO_NS(10));
        vTaskDelay(pdMS_TO_TICKS(5));  // 200Hz spin足够了
    }
}`));

children.push(heading2("5.5 与现有代码的集成方案"));
children.push(para("你不需要重写现有代码。下面是集成后的 app_main 结构："));

children.push(...codeBlock(
`extern "C" void app_main(void) {
    // === 1. 硬件初始化 (不变) ===
    uart_mutex = xSemaphoreCreateMutex();
    smart_baud_init();

    // === 2. micro-ROS 初始化 (新增) ===
    uros_init();  // 初始化 DDS 通信

    // === 3. 创建任务 (增加 micro-ROS spin 任务) ===
    xTaskCreate(uros_spin_task,   "uros_spin",   8192, NULL, 7, NULL);  // 最高优先级
    xTaskCreate(perception_task,  "perception",   4096, NULL, 6, NULL);
    xTaskCreate(control_task,     "control",      4096, NULL, 5, NULL);
}`));

children.push(emptyLine());
children.push(para("然后修改控制任务——不再从运动表读取指令，而是从 micro-ROS 订阅的话题中获取："));
children.push(...codeBlock(
`// 控制任务中:
for (int i = 0; i < SERVO_COUNT; i++) {
    ServoState& st = servo_states[i];
    if (tick < st.next_tick) continue;

    uint8_t id = SERVO_IDS[i];
    uint16_t cmd_pos, cmd_time;

    // 尝试从 micro-ROS 获取最新指令
    if (uros_get_command(id, &cmd_pos, &cmd_time)) {
        // 有来自上位机的指令 → 使用上位机指令
        servo.setPosition(id, cmd_pos, cmd_time);
    } else {
        // 没有上位机指令 → 回退到本地运动表 (本地自主模式)
        MotionTable mt = get_motion_table(id);
        const MotionStep& step = mt.steps[st.step_index];
        servo.setPosition(id, step.position, step.time_ms);
    }
    // ... 后续代码不变
}`));

children.push(emptyLine());
children.push(para("感知任务中增加发布反馈："));
children.push(...codeBlock(
`// 感知任务中, 读到一个舵机的位置后:
int16_t pos = servo.getPosition(id);
uint8_t status = servo.getServoStatus(id);
uros_publish_feedback(id, pos, status);  // 新增: 回传给上位机`));

children.push(heading2("5.6 通信方式选择"));
const commTable = new Table({
  width: { size: 9360, type: WidthType.DXA },
  columnWidths: [1600, 2200, 2200, 3360],
  rows: [
    new TableRow({ children: [
      cell("方式", { bold: true, shading: "D5E8F0" }),
      cell("优点", { bold: true, shading: "D5E8F0" }),
      cell("缺点", { bold: true, shading: "D5E8F0" }),
      cell("推荐场景", { bold: true, shading: "D5E8F0" }),
    ]}),
    new TableRow({ children: [
      cell("UART 串口"),
      cell("简单稳定,不依赖网络"),
      cell("带宽有限(3-6Mbps),需额外串口"),
      cell("初期开发调试,有线控制的机器人"),
    ]}),
    new TableRow({ children: [
      cell("WiFi/UDP"),
      cell("无线,带宽大,可远程控制"),
      cell("延迟不稳定,需配网"),
      cell("移动机器人,灵活部署"),
    ]}),
    new TableRow({ children: [
      cell("Ethernet"),
      cell("极低延迟,高带宽"),
      cell("有线束缚"),
      cell("固定工位,对实时性要求极高"),
    ]}),
  ]
});
children.push(commTable);

children.push(heading2("5.7 ESP32-P4 的资源评估"));
children.push(para("ESP32-P4 有 32MB PSRAM 和双核 RISC-V，完全能满足 micro-ROS 的需求："));
children.push(...codeBlock(
`micro-ROS 栈:      ~50KB RAM
rclc + DDS:        ~30KB RAM
你的舵机控制代码:    ~10KB RAM
FreeRTOS + ESP-IDF: ~100KB RAM
─────────────────────────────
总计:               ~200KB  (P4 绰绰有余)`));

children.push(para("建议：将 micro-ROS spin 任务绑定到 Core 0，舵机控制/感知任务绑定到 Core 1。ESP32-P4 是双核的，可以利用起来。在 xTaskCreate 之后调用 vTaskCoreAffinitySet 即可绑定。"));

children.push(heading2("5.8 开发路线图"));
children.push(para("推荐的渐进式开发路径："));
children.push(emptyLine());
children.push(para("第1步：当前代码跑通，4个舵机稳定运行在30Hz控制+10Hz感知模式。"));
children.push(para("第2步：克隆 micro_ros_espidf_component，用 menuconfig 配置 UART transport。"));
children.push(para("第3步：创建 uros_bridge.cpp，实现基础发布/订阅功能，在 PC 端验证能用 ros2 topic echo 看到 ESP32 发来的舵机位置。"));
children.push(para("第4步：控制任务改为从 ROS 话题接收指令，PC 端用 ros2 topic pub 控制舵机。"));
children.push(para("第5步：添加 QoS 配置、看门狗、断线重连、安全限位等高级特性。"));
children.push(para("第6步：切换到 WiFi/UDP transport，实现无线控制。"));

// ============================================================
// 附录
// ============================================================
children.push(new Paragraph({ children: [new PageBreak()] }));
children.push(heading1("附录 A 常见问题与调试"));

children.push(heading2("Q1: 舵机不响应 ping？"));
children.push(para("检查：1) TX/RX 是否接对（TX接舵机RX，RX接舵机TX），2) 舵机电源是否独立供电（不要从ESP32的3.3V取电），3) 波特率是否匹配。用 smart_baud_init() 自动排查。"));

children.push(heading2("Q2: 控制频率不准？"));
children.push(para("在 vTaskDelayUntil 前后加 GPIO 翻转，用示波器量频率。如果偏差大，检查：1) FreeRTOS tick rate 是否为 1000Hz（在 sdkconfig 中确认），2) 持锁时间是否过长（某个舵机超时拖慢了整个循环）。"));

children.push(heading2("Q3: 栈溢出？"));
children.push(para("症状：系统莫名重启、Guru Meditation Error。排查：在 sdkconfig 中开启 CONFIG_FREERTOS_CHECK_STACK_OVERFLOW=2，任务栈先给 8192 字节跑通再优化。printf 非常耗栈，调试完减少打印。"));

children.push(heading2("Q4: 舵机数量多了控制不过来？"));
children.push(para("32 个舵机在 30Hz 下每周期只有 33ms。用 SYNC_WRITE 指令一次发完所有舵机的位置（约 170 字节 / 1.7ms），而不是逐个 setPosition。这个优化在 DSServo 库中已支持（syncWritePosition 函数）。"));

children.push(new Paragraph({ children: [new PageBreak()] }));
children.push(heading1("附录 B 参考资料"));
children.push(para("FreeRTOS 官方文档: https://www.freertos.org/Documentation/RTOS_book.html"));
children.push(para("ESP-IDF FreeRTOS: https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/system/freertos.html"));
children.push(para("micro-ROS 官方: https://micro.ros.org/"));
children.push(para("micro-ROS ESP32 组件: https://github.com/micro-ROS/micro_ros_espidf_component"));
children.push(para("舵机协议 PDF: D:\\esp\\第四版协议\\第四协议.pdf"));

// ============================================================
// 生成文档
// ============================================================
const doc = new Document({
  styles: {
    default: { document: { run: { font: "Arial", size: 22 } } },
    paragraphStyles: [
      {
        id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 36, bold: true, font: "Arial", color: "1A5276" },
        paragraph: { spacing: { before: 360, after: 240 }, outlineLevel: 0 }
      },
      {
        id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 28, bold: true, font: "Arial", color: "2C3E50" },
        paragraph: { spacing: { before: 240, after: 180 }, outlineLevel: 1 }
      },
      {
        id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 24, bold: true, font: "Arial", color: "34495E" },
        paragraph: { spacing: { before: 180, after: 120 }, outlineLevel: 2 }
      },
    ]
  },
  numbering: {
    config: [
      {
        reference: "bullets",
        levels: [{
          level: 0, format: LevelFormat.BULLET, text: "•",
          alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } }
        }]
      },
    ]
  },
  sections: [{
    properties: {
      page: {
        size: { width: 11906, height: 16838 },  // A4
        margin: { top: 1440, right: 1260, bottom: 1440, left: 1260 }
      }
    },
    headers: {
      default: new Header({
        children: [new Paragraph({
          alignment: AlignmentType.RIGHT,
          children: [new TextRun({ text: "ESP32-P4 舵机控制系统 — 学习指南", font: "Arial", size: 18, color: "999999" })]
        })]
      })
    },
    footers: {
      default: new Footer({
        children: [new Paragraph({
          alignment: AlignmentType.CENTER,
          children: [
            new TextRun({ text: "- ", font: "Arial", size: 18, color: "999999" }),
            new TextRun({ children: [PageNumber.CURRENT], font: "Arial", size: 18, color: "999999" }),
            new TextRun({ text: " -", font: "Arial", size: 18, color: "999999" }),
          ]
        })]
      })
    },
    children: children,
  }]
});

Packer.toBuffer(doc).then(buffer => {
  fs.writeFileSync("D:/servo_1/dsservo2/ESP32_舵机控制_学习指南.docx", buffer);
  console.log("Document created successfully!");
  console.log("File size:", buffer.length, "bytes");
});
