/* Forgehand 图形化编程 · 积木定义 / 工具箱 / Blockly.Python 生成器
 *
 * 引擎完全 vendoring 自 Blockly 9.3.3（Apache-2.0，见 ../blockly/LICENSE-2.0.txt）。
 * 本文件只做"积木定义"这一层：JSON 块定义、toolbox 分类、以及把自定义块
 * 接到 Blockly.Python generator 上（右侧代码面板即时预览）。
 * 运行时执行的代码由后端 graphical.generate_python 重新生成，页面传的代码不执行。
 */
(function () {
  'use strict';
  if (typeof Blockly === 'undefined') return;

  var C = {
    event: '#e05a47', motion: '#3c7dd9', looks: '#8b5cf6',
    control: '#e09a2f', sensing: '#38a3a5', operator: '#4caf50',
    variable: '#d97706', pen: '#0ea5e9', sound: '#ec4899', python: '#64748b', list: '#0891b2', text: '#0d9488', math: '#7c3aed'
  };
  var STMT = {previousStatement: null, nextStatement: null};

  function def(type, message0, args0, colour, extra) {
    var block = {type: type, message0: message0, args0: args0 || [], colour: colour};
    if (extra) Object.keys(extra).forEach(function (k) { block[k] = extra[k]; });
    return block;
  }
  function value(name, check) {
    var v = {type: 'input_value', name: name};
    if (check) v.check = check;
    return v;
  }
  function statement(name) { return {type: 'input_statement', name: name}; }
  function field(name, text) {
    return {type: 'field_input', name: name, text: text};
  }
  function dropdown(name, options) {
    return {type: 'field_dropdown', name: name, options: options};
  }

  var FH_BLOCKS = [
    def('fh_event_start', '当 ▶ 启动', [], C.event, {nextStatement: null}),
    def('fh_event_key', '当按下 %1 键',
      [dropdown('KEY', [['空格', 'space'], ['↑', 'up'], ['↓', 'down'], ['←', 'left'],
        ['→', 'right'], ['回车', 'enter'], ['A', 'a'], ['B', 'b'], ['C', 'c']])],
      C.event, {nextStatement: null}),
    def('fh_event_click', '当角色被点击', [], C.event, {nextStatement: null}),
    def('fh_event_message', '当收到消息 %1', [field('MSG', '消息1')], C.event, {nextStatement: null}),
    def('fh_broadcast', '广播消息 %1', [field('MSG', '消息1')], C.event, STMT),
    def('fh_move', '移动 %1 步', [value('STEPS')], C.motion, STMT),
    def('fh_turn', '右转 %1 度', [value('DEG')], C.motion, STMT),
    def('fh_say', '说 %1', [value('TEXT')], C.looks, STMT),
    def('fh_show', '显示', [], C.looks, STMT),
    def('fh_hide', '隐藏', [], C.looks, STMT),
    def('fh_color', '把画笔颜色设为 %1', [value('COLOR')], C.looks, STMT),
    def('fh_repeat', '重复 %1 次 %2', [value('TIMES'), statement('DO')], C.control, STMT),
    def('fh_if', '如果 %1 那么 %2', [value('COND'), statement('DO')], C.control, STMT),
    def('fh_wait', '等待 %1 秒', [value('SECONDS')], C.control, STMT),
    def('fh_sense_x', 'x 坐标', [], C.sensing, {output: 'Number'}),
    def('fh_sense_y', 'y 坐标', [], C.sensing, {output: 'Number'}),
    def('fh_sense_heading', '方向', [], C.sensing, {output: 'Number'}),
    def('fh_number', '%1', [field('NUM', '10')], C.operator, {output: 'Number'}),
    def('fh_text', '文字 %1', [field('TEXT', '你好')], C.operator, {output: 'String'}),
    def('fh_arith', '%1 %2 %3', [value('A'),
      dropdown('OP', [['+', '+'], ['−', '-'], ['×', '*'], ['÷', '/'], ['除以…取余', '%']]), value('B')],
      C.operator, {output: 'Number'}),
    def('fh_compare', '%1 %2 %3', [value('A'),
      dropdown('OP', [['>', '>'], ['<', '<'], ['=', '=='], ['≥', '>='], ['≤', '<='], ['≠', '!=']]),
      value('B')], C.operator, {output: 'Boolean'}),
    def('fh_var_create', '创建变量 %1 设为 %2',
      [field('VAR', '分数'), value('VALUE')], C.variable, STMT),
    def('fh_var_set', '设置 %1 为 %2', [field('VAR', '分数'), value('VALUE')], C.variable, STMT),
    def('fh_var_change', '将 %1 增加 %2', [field('VAR', '分数'), value('VALUE')], C.variable, STMT),
    def('fh_var_get', '变量 %1', [field('VAR', '分数')], C.variable, {output: null}),
    def('fh_goto_xy', '移到 x %1 y %2', [value('X'), value('Y')], C.motion, STMT),
    def('fh_change_x', '将 x 坐标增加 %1', [value('DX')], C.motion, STMT),
    def('fh_change_y', '将 y 坐标增加 %1', [value('DY')], C.motion, STMT),
    def('fh_point', '面向 %1 度', [value('DEG')], C.motion, STMT),
    def('fh_say_for', '说 %1 %2 秒', [value('TEXT'), value('SECONDS')], C.looks, STMT),
    def('fh_size', '将大小设为 %1', [value('SIZE')], C.looks, STMT),
    def('fh_if_else', '如果 %1 那么 %2 否则 %3',
      [value('COND'), statement('DO'), statement('ELSE')], C.control, STMT),
    def('fh_random', '在 %1 和 %2 之间取随机数', [value('A'), value('B')],
      C.operator, {output: 'Number'}),
    def('fh_join', '连接 %1 和 %2', [value('A'), value('B')],
      C.operator, {output: 'String'}),
    def('fh_touching_edge', '碰到边缘？', [], C.sensing, {output: 'Boolean'}),
    def('fh_pen_down', '落笔', [], C.sensing, STMT),
    def('fh_pen_up', '抬笔', [], C.sensing, STMT),
    def('fh_clear', '清空画布', [], C.looks, STMT),
    def('fh_beep', '响铃', [], C.looks, STMT),
    def('fh_py_call', 'Python %1 参数 %2 %3',
      [dropdown('FN', [['len', 'len'], ['abs', 'abs'], ['sum', 'sum'], ['min', 'min'],
        ['max', 'max'], ['round', 'round'], ['pow', 'pow'], ['divmod', 'divmod'],
        ['range', 'range'], ['str', 'str'], ['int', 'int'], ['float', 'float'],
        ['bool', 'bool'], ['list', 'list'], ['tuple', 'tuple'], ['set', 'set'],
        ['dict', 'dict'], ['frozenset', 'frozenset'], ['complex', 'complex'],
        ['type', 'type'], ['repr', 'repr'], ['ascii', 'ascii'], ['format', 'format'],
        ['chr', 'chr'], ['ord', 'ord'], ['hex', 'hex'], ['bin', 'bin'], ['oct', 'oct'],
        ['any', 'any'], ['all', 'all'], ['sorted', 'sorted'], ['reversed', 'reversed'],
        ['enumerate', 'enumerate'], ['zip', 'zip'], ['isinstance', 'isinstance'],
        ['iter', 'iter'], ['next', 'next'], ['hash', 'hash'], ['id', 'id']]),
       value('A'), value('B')], C.python, {output: null}),
    def('fh_py_print', 'print 打印 %1', [value('VALUE')], C.python, STMT),
    def('fh_for_each', '对 %1 中的每个 %2 执行 %3',
      [value('ITER'), field('VAR', 'item'), statement('DO')], C.python, STMT),
    def('fh_repeat_until', '重复执行直到 %1 %2',
      [value('COND'), statement('DO')], C.control, STMT),
    def('fh_break', '跳出循环', [], C.control, STMT),
    def('fh_continue', '继续下一次循环', [], C.control, STMT),
    def('fh_list_new', '创建空列表', [], C.list, {output: 'Array'}),
    def('fh_list_add', '把 %1 加入列表 %2',
      [value('VALUE'), value('LIST')], C.list, STMT),
    def('fh_list_get', '列表 %1 的第 %2 项',
      [value('LIST'), value('INDEX')], C.list, {output: null}),
    def('fh_list_set', '把列表 %1 的第 %2 项设为 %3',
      [value('LIST'), value('INDEX'), value('VALUE')], C.list, STMT),
    def('fh_list_remove', '删除列表 %1 的第 %2 项',
      [value('LIST'), value('INDEX')], C.list, STMT),
    def('fh_list_len', '列表 %1 的长度', [value('LIST')], C.list, {output: 'Number'}),
    def('fh_text_len', '文本 %1 的长度', [value('TEXT')], C.text, {output: 'Number'}),
    def('fh_text_find', '在文本 %1 中查找 %2',
      [value('TEXT'), value('SUB')], C.text, {output: 'Number'}),
    def('fh_text_replace', '把文本 %1 中的 %2 替换为 %3',
      [value('TEXT'), value('OLD'), value('NEW')], C.text, {output: 'String'}),
    def('fh_text_upper', '文本 %1 转大写', [value('TEXT')], C.text, {output: 'String'}),
    def('fh_text_lower', '文本 %1 转小写', [value('TEXT')], C.text, {output: 'String'}),
    def('fh_text_split', '用 %2 分割文本 %1',
      [value('TEXT'), value('SEP')], C.text, {output: 'Array'}),
    def('fh_math', '数学 %1(%2)',
      [dropdown('FN', [['√', 'sqrt'], ['向下取整', 'floor'], ['向上取整', 'ceil'],
        ['sin', 'sin'], ['cos', 'cos'], ['tan', 'tan'], ['log', 'log'],
        ['exp', 'exp'], ['绝对值', 'fabs']]), value('A')], C.math, {output: 'Number'}),
    def('fh_math_pi', 'π', [], C.math, {output: 'Number'})
  ];
  Blockly.defineBlocksWithJsonArray(FH_BLOCKS);

  // ---------- 工具箱分类（与后端 graphical.CATEGORIES 同顺序同配色） ----------
  function shadowNum(n) {
    return '<value name="%N%"><shadow type="fh_number"><field name="NUM">' +
      n + '</field></shadow></value>';
  }
  function block(xml) { return '<block type="' + xml + '">'; }

  var FH_TOOLBOX =
    '<xml xmlns="https://developers.google.com/blockly/xml" id="fhToolbox">' +
    '<category name="事件" colour="' + C.event + '">' +
      '<block type="fh_event_start"></block>' +
      '<block type="fh_event_key"></block><block type="fh_event_click"></block>' +
      '<block type="fh_event_message"></block><block type="fh_broadcast"></block></category>' +
    '<category name="运动" colour="' + C.motion + '">' +
      '<block type="fh_move">' + shadowNum(10).replace('%N%', 'STEPS') + '</block>' +
      '<block type="fh_turn">' + shadowNum(90).replace('%N%', 'DEG') + '</block>' +
      '<block type="fh_goto_xy">' + shadowNum(0).replace('%N%', 'X') +
        shadowNum(0).replace('%N%', 'Y') + '</block>' +
      '<block type="fh_change_x">' + shadowNum(10).replace('%N%', 'DX') + '</block>' +
      '<block type="fh_change_y">' + shadowNum(10).replace('%N%', 'DY') + '</block>' +
      '<block type="fh_point">' + shadowNum(90).replace('%N%', 'DEG') + '</block></category>' +
    '<category name="外观" colour="' + C.looks + '">' +
      '<block type="fh_say"><value name="TEXT"><shadow type="fh_text">' +
        '<field name="TEXT">你好！</field></shadow></value></block>' +
      '<block type="fh_show"></block><block type="fh_hide"></block>' +
      '<block type="fh_color"><value name="COLOR"><shadow type="fh_text">' +
        '<field name="TEXT">#60a5fa</field></shadow></value></block>' +
      '<block type="fh_say_for"><value name="TEXT"><shadow type="fh_text">' +
        '<field name="TEXT">你好！</field></shadow></value>' + shadowNum(1).replace('%N%', 'SECONDS') + '</block>' +
      '<block type="fh_size">' + shadowNum(9).replace('%N%', 'SIZE') + '</block>' +
      '<block type="fh_clear"></block></category>' +
    '<category name="控制" colour="' + C.control + '">' +
      '<block type="fh_repeat">' + shadowNum(4).replace('%N%', 'TIMES') + '</block>' +
      '<block type="fh_if"><value name="COND"><shadow type="fh_compare">' +
        '<value name="A"><shadow type="fh_number"><field name="NUM">5</field></shadow></value>' +
        '<value name="B"><shadow type="fh_number"><field name="NUM">3</field></shadow></value>' +
        '</shadow></value></block>' +
      '<block type="fh_wait">' + shadowNum(1).replace('%N%', 'SECONDS') + '</block>' +
      '<block type="fh_repeat_until"><value name="COND"><shadow type="fh_compare">' +
        '<value name="A"><shadow type="fh_number"><field name="NUM">1</field></shadow></value>' +
        '<value name="B"><shadow type="fh_number"><field name="NUM">0</field></shadow></value>' +
        '</shadow></value></block>' +
      '<block type="fh_break"></block><block type="fh_continue"></block>' +
      '<block type="fh_if_else"><value name="COND"><shadow type="fh_compare">' +
        '<value name="A"><shadow type="fh_number"><field name="NUM">5</field></shadow></value>' +
        '<value name="B"><shadow type="fh_number"><field name="NUM">3</field></shadow></value>' +
        '</shadow></value></block></category>' +
    '<category name="画笔" colour="' + C.pen + '">' +
      '<block type="fh_pen_down"></block><block type="fh_pen_up"></block>' +
      '<block type="fh_clear"></block></category>' +
    '<category name="声音" colour="' + C.sound + '">' +
      '<block type="fh_beep"></block></category>' +
    '<category name="侦测" colour="' + C.sensing + '">' +
      '<block type="fh_sense_x"></block><block type="fh_sense_y"></block>' +
      '<block type="fh_sense_heading"></block><block type="fh_touching_edge"></block></category>' +
    '<category name="运算" colour="' + C.operator + '">' +
      '<block type="fh_number"></block><block type="fh_text"></block>' +
      '<block type="fh_arith"><value name="A"><shadow type="fh_number"><field name="NUM">1</field></shadow></value>' +
        '<value name="B"><shadow type="fh_number"><field name="NUM">1</field></shadow></value></block>' +
      '<block type="fh_compare"></block><block type="fh_random"></block>' +
      '<block type="fh_join"></block></category>' +
    '<category name="列表" colour="' + C.list + '">' +
      '<block type="fh_list_new"></block>' +
      '<block type="fh_list_add"></block><block type="fh_list_get"></block>' +
      '<block type="fh_list_set"></block><block type="fh_list_remove"></block>' +
      '<block type="fh_list_len"></block></category>' +
    '<category name="文本" colour="' + C.text + '">' +
      '<block type="fh_text_len"><value name="TEXT"><shadow type="fh_text">' +
        '<field name="TEXT">你好</field></shadow></value></block>' +
      '<block type="fh_text_find"></block><block type="fh_text_replace"></block>' +
      '<block type="fh_text_upper"></block><block type="fh_text_lower"></block>' +
      '<block type="fh_text_split"></block></category>' +
    '<category name="数学" colour="' + C.math + '">' +
      '<block type="fh_math"></block><block type="fh_math_pi"></block></category>' +
    '<category name="Python 函数" colour="' + C.python + '">' +
      '<block type="fh_py_call"></block>' +
      '<block type="fh_py_print"><value name="VALUE"><shadow type="fh_text">' +
        '<field name="TEXT">你好</field></shadow></value></block>' +
      '<block type="fh_for_each"><field name="VAR">item</field>' +
        '<value name="ITER"><shadow type="fh_py_call"><field name="FN">range</field>' +
        '<value name="A"><shadow type="fh_number"><field name="NUM">5</field></shadow></value>' +
        '</shadow></value></block></category>' +
    '<category name="变量" colour="' + C.variable + '">' +
      '<block type="fh_var_create">' + shadowNum(0).replace('%N%', 'VALUE') + '</block>' +
      '<block type="fh_var_set">' + shadowNum(1).replace('%N%', 'VALUE') + '</block>' +
      '<block type="fh_var_change">' + shadowNum(1).replace('%N%', 'VALUE') + '</block>' +
      '<block type="fh_var_get"></block></category>' +
    '</xml>';

  // ---------- Blockly.Python generator：右侧代码面板即时预览 ----------
  // Blockly 9.3.3 的 python_compressed.js 是旧式注册表（generator[type]），
  // 新版 forBlock 也一并挂上，两代 API 都能用；值块返回 [code, order]。
  var P = Blockly.Python && (Blockly.Python.pythonGenerator || Blockly.Python);
  if (P) {
    var reg = function (type, fn) {
      P[type] = fn;
      if (P.forBlock) P.forBlock[type] = fn;
    };
    var genOf = function (g) { return g || P; };
    var val = function (b, name, g) {
      return g.valueToCode(b, name, g.ORDER_NONE) || '0';
    };
    var stmt = function (b, name, g) {
      return g.statementToCode(b, name) || g.INDENT + 'pass\n';
    };
    var lit = function (s) { return JSON.stringify(String(s == null ? '' : s)); };
    var atom = function (code, g) { return [code, g.ORDER_ATOMIC]; };
    var statement = function (type, make) {
      reg(type, function (b, g) { return make(b, genOf(g)) + '\n'; });
    };

    reg('fh_event_start', function () { return '# 当 ▶ 启动\n'; });
    reg('fh_event_key', function (b) { return '# 当按下 ' + b.getFieldValue('KEY') + ' 键\n'; });
    reg('fh_event_click', function () { return '# 当角色被点击\n'; });
    reg('fh_event_message', function (b) { return '# 当收到消息 ' + b.getFieldValue('MSG') + '\n'; });
    statement('fh_broadcast', function (b) { return 'fh.broadcast(' + lit(b.getFieldValue('MSG')) + ')'; });
    statement('fh_move', function (b, g) { return 'fh.move(' + val(b, 'STEPS', g) + ')'; });
    statement('fh_turn', function (b, g) { return 'fh.turn(' + val(b, 'DEG', g) + ')'; });
    statement('fh_goto_xy', function (b, g) { return 'fh.goto(' + val(b, 'X', g) + ', ' + val(b, 'Y', g) + ')'; });
    statement('fh_change_x', function (b, g) { return 'fh.change_x(' + val(b, 'DX', g) + ')'; });
    statement('fh_change_y', function (b, g) { return 'fh.change_y(' + val(b, 'DY', g) + ')'; });
    statement('fh_point', function (b, g) { return 'fh.point(' + val(b, 'DEG', g) + ')'; });
    statement('fh_say', function (b, g) { return 'fh.say(' + val(b, 'TEXT', g) + ')'; });
    statement('fh_show', function () { return 'fh.show()'; });
    statement('fh_hide', function () { return 'fh.hide()'; });
    statement('fh_say_for', function (b, g) { return 'fh.say_for(' + val(b, 'TEXT', g) + ', ' + val(b, 'SECONDS', g) + ')'; });
    statement('fh_size', function (b, g) { return 'fh.size(' + val(b, 'SIZE', g) + ')'; });
    statement('fh_clear', function () { return 'fh.clear()'; });
    statement('fh_pen_down', function () { return 'fh.pen_down()'; });
    statement('fh_pen_up', function () { return 'fh.pen_up()'; });
    statement('fh_beep', function () { return 'fh.beep()'; });
    statement('fh_py_print', function (b, g) { return 'fh.py_print(' + val(b, 'VALUE', g) + ')'; });
    statement('fh_break', function () { return 'break'; });
    statement('fh_continue', function () { return 'continue'; });
    statement('fh_list_add', function (b, g) { return 'fh.list_add(' + val(b, 'LIST', g) + ', ' + val(b, 'VALUE', g) + ')'; });
    statement('fh_list_set', function (b, g) { return 'fh.list_set(' + val(b, 'LIST', g) + ', ' + val(b, 'INDEX', g) + ', ' + val(b, 'VALUE', g) + ')'; });
    statement('fh_list_remove', function (b, g) { return 'fh.list_remove(' + val(b, 'LIST', g) + ', ' + val(b, 'INDEX', g) + ')'; });
    reg('fh_repeat_until', function (b, g) {
      g = genOf(g);
      return 'for _fh_until in range(1000):\n' + g.INDENT + 'if bool(' +
        val(b, 'COND', g) + '): break\n' + stmt(b, 'DO', g);
    });
    reg('fh_for_each', function (b, g) {
      g = genOf(g);
      var v = b.getFieldValue('VAR');
      return 'for _fh_item in ' + val(b, 'ITER', g) + ':\n' +
        g.INDENT + 'fh.set_var(' + lit(v) + ', _fh_item)\n' + stmt(b, 'DO', g);
    });
    statement('fh_color', function (b, g) { return 'fh.color(' + val(b, 'COLOR', g) + ')'; });
    statement('fh_wait', function (b, g) {
      return 'fh.wait(min(' + val(b, 'SECONDS', g) + ', 2.0))';
    });
    reg('fh_repeat', function (b, g) {
      g = genOf(g);
      return 'for _i in range(min(200, max(0, int(' + val(b, 'TIMES', g) + '))))):\n' +
        stmt(b, 'DO', g);
    });
    reg('fh_if', function (b, g) {
      g = genOf(g);
      return 'if bool(' + val(b, 'COND', g) + '):\n' + stmt(b, 'DO', g);
    });
    reg('fh_if_else', function (b, g) {
      g = genOf(g);
      return 'if bool(' + val(b, 'COND', g) + '):\n' + stmt(b, 'DO', g) +
        'else:\n' + stmt(b, 'ELSE', g);
    });
    statement('fh_var_create', function (b, g) {
      return 'fh.create_var(' + lit(b.getFieldValue('VAR')) + ', ' + val(b, 'VALUE', g) + ')';
    });
    statement('fh_var_set', function (b, g) {
      return 'fh.set_var(' + lit(b.getFieldValue('VAR')) + ', ' + val(b, 'VALUE', g) + ')';
    });
    statement('fh_var_change', function (b, g) {
      return 'fh.change_var(' + lit(b.getFieldValue('VAR')) + ', ' + val(b, 'VALUE', g) + ')';
    });
    reg('fh_number', function (b, g) {
      var n = Number(b.getFieldValue('NUM'));
      return atom(isFinite(n) ? String(n) : '0', genOf(g));
    });
    reg('fh_text', function (b, g) {
      return atom(lit(b.getFieldValue('TEXT')), genOf(g));
    });
    reg('fh_var_get', function (b, g) {
      return atom('fh.get_var(' + lit(b.getFieldValue('VAR')) + ')', genOf(g));
    });
    reg('fh_sense_x', function (b, g) { return atom('fh.x', genOf(g)); });
    reg('fh_sense_y', function (b, g) { return atom('fh.y', genOf(g)); });
    reg('fh_sense_heading', function (b, g) { return atom('fh.heading', genOf(g)); });
    reg('fh_touching_edge', function (b, g) { return atom('fh.touching_edge()', genOf(g)); });
    reg('fh_random', function (b, g) {
      g = genOf(g);
      return atom('fh.random(' + val(b, 'A', g) + ', ' + val(b, 'B', g) + ')', g);
    });
    reg('fh_join', function (b, g) {
      g = genOf(g);
      return atom('fh.join(' + val(b, 'A', g) + ', ' + val(b, 'B', g) + ')', g);
    });
    reg('fh_list_new', function (b, g) { return atom('[]', genOf(g)); });
    reg('fh_list_get', function (b, g) {
      g = genOf(g);
      return atom('fh.list_get(' + val(b, 'LIST', g) + ', ' + val(b, 'INDEX', g) + ')', g);
    });
    reg('fh_list_len', function (b, g) {
      g = genOf(g);
      return atom('fh.list_len(' + val(b, 'LIST', g) + ')', g);
    });
    reg('fh_text_len', function (b, g) {
      g = genOf(g);
      return atom('fh.text_len(' + val(b, 'TEXT', g) + ')', g);
    });
    reg('fh_text_find', function (b, g) {
      g = genOf(g);
      return atom('fh.text_find(' + val(b, 'TEXT', g) + ', ' + val(b, 'SUB', g) + ')', g);
    });
    reg('fh_text_replace', function (b, g) {
      g = genOf(g);
      return atom('fh.text_replace(' + val(b, 'TEXT', g) + ', ' + val(b, 'OLD', g) + ', ' + val(b, 'NEW', g) + ')', g);
    });
    reg('fh_text_upper', function (b, g) {
      g = genOf(g);
      return atom('fh.text_upper(' + val(b, 'TEXT', g) + ')', g);
    });
    reg('fh_text_lower', function (b, g) {
      g = genOf(g);
      return atom('fh.text_lower(' + val(b, 'TEXT', g) + ')', g);
    });
    reg('fh_text_split', function (b, g) {
      g = genOf(g);
      return atom('fh.text_split(' + val(b, 'TEXT', g) + ', ' + val(b, 'SEP', g) + ')', g);
    });
    reg('fh_math', function (b, g) {
      g = genOf(g);
      return atom('fh.math(' + lit(b.getFieldValue('FN')) + ', ' + val(b, 'A', g) + ')', g);
    });
    reg('fh_math_pi', function (b, g) { return atom('_fh_math.pi', genOf(g)); });
    reg('fh_py_call', function (b, g) {
      g = genOf(g);
      var fn = b.getFieldValue('FN');
      var args = [];
      if (b.getInput('A')) args.push(val(b, 'A', g));
      if (b.getInput('B')) args.push(val(b, 'B', g));
      return atom(fn + '(' + args.join(', ') + ')', g);
    });
    reg('fh_arith', function (b, g) {
      g = genOf(g);
      var a = val(b, 'A', g), c = val(b, 'B', g), op = b.getFieldValue('OP');
      if (op === '/') return atom('fh.div(' + a + ', ' + c + ')', g);
      return ['(' + a + ' ' + (op || '+') + ' ' + c + ')', g.ORDER_NONE];
    });
    reg('fh_compare', function (b, g) {
      g = genOf(g);
      return atom('fh.cmp(' + val(b, 'A', g) + ', ' + val(b, 'B', g) + ', ' +
        lit(b.getFieldValue('OP')) + ')', g);
    });
  }

  window.FH_TOOLBOX = FH_TOOLBOX;
  window.FH_BLOCKS = FH_BLOCKS;
  window.FH_PYTHON = P;
})();
