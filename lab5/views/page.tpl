% rebase('base',title=title)
% if mode=='index':
    <form class="line">
        <input name="q" value="{{q}}" placeholder="Прізвище, група або залікова книжка" aria-label="Пошук">
        <button>Знайти</button>
        <a href="/">Усі</a>
        <a class="btn" href="/new">+ Додати студента</a>
    </form>
    <section>
        <table>
            <thead>
                <tr>
                    <th>Студент</th>
                    <th>Залікова книжка</th>
                    <th>Група</th>
                    <th>Стипендія</th>
                    <th>Дії</th>
                </tr>
            </thead>
            <tbody>
                % for s in rows:
                    <tr>
                        <td>
                            <b>{{s['last_name']}} {{s['first_name']}}</b>
                        </td>
                        <td>{{s['record_book_number']}}</td>
                        <td>{{s['group_number']}}</td>
                        <td>{{s['scholarship_percent']}}%</td>
                        <td>
                            <a href="/session/{{s['student_id']}}">Сесія</a>
                            <a href="/edit/{{s['student_id']}}">Картка</a>
                        </td>
                    </tr>
                % end
            </tbody>
        </table>
        % if not rows:
            <p>Студентів не знайдено.</p>
        % end
    </section>
% elif mode=='edit':
    <form class="panel" method="post">
        <label>Група, спеціальність і кафедра
            <select name="group_id" required>
                <option value="">Оберіть групу</option>
                % for key,label in groups:
                    <option value="{{key}}" {{'selected' if s.get('group_id')==key else ''}}>{{label}}</option>
                % end
            </select>
        </label>
        <div class="grid">
            % for key,label in fields.items():
                <label>{{label}}
                    <input name="{{key}}" maxlength="100" value="{{s.get(key) or ''}}" {{'required' if key!='patronymic' else ''}}>
                </label>
            % end
        </div>
        <p>Після зміни групи чи міста реєстрації повторно нарахуйте стипендію.</p>
        <button>Зберегти</button>
        <a href="/">Скасувати</a>
    </form>
    % if s:
        <form class="panel" method="post" action="/delete/{{s['student_id']}}">
            <label>
                <input type="checkbox" required name="confirm" value="yes"> Видалити картку разом з усіма результатами сесії
            </label>
            <button class="red">Видалити</button>
        </form>
    % end
% elif mode=='session':
    <p>{{s['record_book_number']}} · {{s['group_number']}} · {{s['specialty']}} · <a href="/edit/{{s['student_id']}}">Редагувати картку</a>
    </p>
    <p>{{s['faculty']}} · {{s['department']}}</p>
    <section>
        <table>
            <thead>
                <tr>
                    <th>Предмет</th>
                    <th>Контроль</th>
                    <th>Результат</th>
                    <th>Змінити</th>
                </tr>
            </thead>
            <tbody>
                % for r in rows:
                    % exam=r['assessment_type']=='exam'
                    % value=str(r['grade']) if exam else ('yes' if r['credit_passed'] else 'no')
                    % opts={str(x):str(x) for x in range(2,6)} if exam else {'yes':'Зараховано','no':'Не зараховано'}
                    <tr>
                        <td>{{r['subject']}}</td>
                        <td>{{'Іспит' if exam else 'Залік'}}</td>
                        <td>
                            <b>{{opts[value] if r['result_id'] else 'Відсутній'}}</b>
                        </td>
                        <td>
                            <form method="post">
                                <input type="hidden" name="item" value="{{r['group_subject_id']}}">
                                <select name="value" aria-label="{{r['subject']}}" required>
                                    <option value="">Оберіть</option>
                                    % for key,label in opts.items():
                                        <option value="{{key}}">{{label}}</option>
                                    % end
                                    % if r['result_id']:
                                        <option value="remove">Видалити результат</option>
                                    % end
                                </select>
                                <button>Зберегти</button>
                            </form>
                        </td>
                    </tr>
                % end
            </tbody>
        </table>
    </section>
    <p>Нараховано {{s['scholarship_percent']}}%. Після зміни результатів <a href="/report/awards?id={{s['department_id']}}">перерахуйте стипендії кафедри</a>.</p>
% elif mode=='report':
    <div class="tabs">
        % for key,info in reports.items():
            <a class="{{'active' if name==key else ''}}" href="/report/{{key}}">{{info[0]}}</a>
        % end
    </div>
    % if choices:
        <form class="line">
            <select name="id" aria-label="Підрозділ">
                % for key,label in choices:
                    <option value="{{key}}" {{'selected' if key==selected else ''}}>{{label}}</option>
                % end
            </select>
            <button>Показати</button>
        </form>
    % end
    <section>
        <table>
            <thead>
                <tr>
                    % for head in headers:
                        <th>{{head}}</th>
                    % end
                </tr>
            </thead>
            <tbody>
                % for row in rows:
                    <tr>
                        % for cell in row:
                            <td>{{cell}}</td>
                        % end
                    </tr>
                % end
            </tbody>
        </table>
        % if not rows:
            <p>За цими умовами записів немає.</p>
        % end
    </section>
    % if name=='awards':
        <form method="post" action="/award">
            <input type="hidden" name="id" value="{{selected}}">
            <p>Перерахунок охоплює всіх студентів підрозділу «{{dict(choices)[selected]}}». Тим, хто не має права на стипендію, буде записано 0%.</p>
            <button>Нарахувати стипендії кафедрі</button>
        </form>
    % end
% else:
    <section class="panel">
        <p>{{message}}</p>
        <a href="/">До списку студентів</a>
    </section>
% end
